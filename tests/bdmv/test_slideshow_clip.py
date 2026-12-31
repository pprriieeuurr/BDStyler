"""The video of a slideshow (``bdmv/slideshow_clip.py``): the parts it is made of, and the file
that the real ffmpeg makes of them (integration).
"""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import DiscPlan, SlidePlan, SlideshowPlan, compile_project
from bdstyler.bdmv.slideshow_clip import frames_at, render_slideshow, segments, work_bytes
from bdstyler.core.slideshow import new_slideshow_title
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_59_94,
    Action,
    ActionKind,
    Button,
    FitMode,
    FrameRate,
    Project,
    Rect,
    Slide,
    Slideshow,
    SlideTransition,
    Title,
)
from bdstyler.tasks import BackendError, OperationCancelled, TaskContext

SIZE = (640, 360)


def plan_of(
    photos: Sequence[Path],
    durations: Sequence[int],
    *,
    transition: SlideTransition = SlideTransition.FADE,
    fade_ms: int = 1000,
    fit: FitMode = FitMode.CONTAIN,
    music: Path | None = None,
) -> SlideshowPlan:
    show = Slideshow(
        slides=[
            Slide(path=path, duration_ms=ms) for path, ms in zip(photos, durations, strict=True)
        ],
        transition=transition,
        transition_ms=fade_ms,
        fit=fit,
        music=music,
    )
    return SlideshowPlan(
        slides=tuple(
            SlidePlan(path=slide.path, start_ms=start)
            for slide, start in zip(show.slides, show.starts_ms(), strict=True)
        ),
        fade_ms=show.fade_ms,
        duration_ms=show.duration_ms,
        fit=show.fit,
        music=show.music,
    )


class TestSegments:
    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_25, FPS_59_94])
    @pytest.mark.parametrize(
        ("durations", "fade_ms"),
        [
            ([3000, 3000, 3000], 1000),
            ([2000, 2000, 2000, 2000], 1000),  # a photo in the middle only fades
            ([5000, 1001, 4321], 200),
            ([1000], 1000),
            ([4000, 4000], 0),
        ],
    )
    def test_the_parts_add_up_to_the_pictures_of_the_show(
        self, rate: FrameRate, durations: list[int], fade_ms: int
    ) -> None:
        photos = [Path(f"{number}.jpg") for number in range(len(durations))]
        transition = SlideTransition.FADE if fade_ms else SlideTransition.CUT
        show = plan_of(photos, durations, transition=transition, fade_ms=fade_ms or 1000)
        parts = segments(show, rate)
        assert all(part.frames > 0 for part in parts)
        assert sum(part.frames for part in parts) == frames_at(show.duration_ms, rate)
        # held, then faded into the next, photo after photo
        order = [(part.photo, part.next is not None) for part in parts]
        assert order == sorted(order)
        for part in parts:
            assert part.next in (None, part.photo + 1)
        if not fade_ms:
            assert all(part.next is None for part in parts)

    def test_a_photo_is_alone_from_its_start(self) -> None:
        show = plan_of([Path("a"), Path("b")], [3000, 3000])
        assert [slide.start_ms for slide in show.slides] == [0, 3000]
        assert show.duration_ms == 5000
        # a alone 2 s, faded into b for 1 s (ending where b starts), then b alone 2 s
        assert [(p.photo, p.next, p.frames) for p in segments(show, FPS_25)] == [
            (0, None, 50),
            (0, 1, 25),
            (1, None, 50),
        ]

    def test_the_rate_of_a_fraction_counts_to_the_nearest_picture(self) -> None:
        assert frames_at(0, FPS_23_976) == 0
        assert frames_at(1000, FPS_23_976) == 24
        assert frames_at(7000, FPS_59_94) == 420

    def test_the_work_files_grow_with_the_show(self) -> None:
        def disc_of(title: Title) -> DiscPlan:
            project = Project.new("Photos")
            project.add_title(title)
            play = Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
            button = Button(label="Voir", rect=Rect(100, 100, 400, 100), actions=[play])
            project.menus[0].elements.append(button)
            return compile_project(project)

        assert work_bytes(disc_of(Title(name="Film", source_path=Path("film.mkv")))) == 0
        one = work_bytes(disc_of(new_slideshow_title([Path("a.jpg")])))
        hundred = work_bytes(disc_of(new_slideshow_title([Path("a.jpg")] * 100)))
        assert 0 < one < hundred


# --------------------------------------------------------------------------- #
# With the real ffmpeg
# --------------------------------------------------------------------------- #
FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def run(*arguments: str | Path) -> bytes:
    assert FFMPEG is not None
    command = [FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", *map(str, arguments)]
    return subprocess.run(command, check=True, capture_output=True, timeout=120).stdout


def with_orientation(jpeg: bytes, orientation: int) -> bytes:
    """``jpeg`` with an Exif segment that says how the camera was held."""
    tiff = (
        b"II*\x00"
        + struct.pack("<IH", 8, 1)
        + struct.pack("<HHIHH", 0x0112, 3, 1, orientation, 0)
        + struct.pack("<I", 0)
    )
    payload = b"Exif\x00\x00" + tiff
    return jpeg[:2] + b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload + jpeg[2:]


@pytest.fixture(scope="module")
def photos(tmp_path_factory: pytest.TempPathFactory) -> list[Path]:
    """A red photo, one stored lying (green then blue seen from the top once turned), and a PNG
    yellow on its left half and transparent on the right one, under awkward names."""
    if FFMPEG is None:
        pytest.skip("ffmpeg required")
    folder = tmp_path_factory.mktemp("photos %d [été]")
    red = folder / "rouge 100%.jpg"
    run("-f", "lavfi", "-i", "color=c=0xC00000:s=640x360", "-frames:v", "1", "-update", "1", red)
    lying = folder / "couchée.jpg"
    run(
        "-f", "lavfi", "-i", "color=c=0x00A000:s=320x480", "-f", "lavfi",
        "-i", "color=c=0x0000C0:s=320x480", "-filter_complex", "hstack", "-frames:v", "1",
        "-update", "1", lying,
    )  # fmt: skip
    lying.write_bytes(with_orientation(lying.read_bytes(), 6))
    clear = folder / "moitié.png"
    run(
        "-f", "lavfi", "-i",
        "color=c=white:s=640x360,format=rgba,geq=r=255:g=255:b=0:a='if(lt(X,320),255,0)'",
        "-frames:v", "1", "-update", "1", clear,
    )  # fmt: skip
    return [red, lying, clear]


@pytest.fixture(scope="module")
def music(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Two seconds of a tone, which a longer show repeats."""
    if FFMPEG is None:
        pytest.skip("ffmpeg required")
    path = tmp_path_factory.mktemp("music") / "air.mp3"
    run("-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-ac", "2", path)
    return path


def pictures(video: Path, numbers: Sequence[int], size: tuple[int, int] = SIZE) -> list[bytes]:
    """Pictures ``numbers`` (in increasing order) of ``video``, as RGB."""
    chosen = "+".join(f"eq(n\\,{number})" for number in numbers)
    data = run(
        "-i", video, "-vf",
        f"select='{chosen}',scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=rgb24",
        "-fps_mode", "passthrough", "-f", "rawvideo", "-",
    )  # fmt: skip
    length = size[0] * size[1] * 3
    assert len(data) == length * len(numbers)
    return [data[k * length : (k + 1) * length] for k in range(len(numbers))]


def pixel(picture: bytes, x: int, y: int, width: int = SIZE[0]) -> tuple[int, int, int]:
    offset = (y * width + x) * 3
    r, g, b = picture[offset : offset + 3]
    return r, g, b


def near(color: tuple[int, int, int], expected: tuple[int, int, int]) -> bool:
    return all(abs(a - b) <= 24 for a, b in zip(color, expected, strict=True))


def streams(video: Path) -> list[dict[str, object]]:
    assert FFPROBE is not None
    command = [
        FFPROBE, "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(video),
    ]  # fmt: skip
    done = subprocess.run(command, check=True, capture_output=True, timeout=120)
    found: list[dict[str, object]] = json.loads(done.stdout)["streams"]
    return found


def loudness_db(video: Path, start: float, length: float) -> float:
    """The mean volume of the sound of ``video`` over ``length`` s from ``start``."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-ss", f"{start}", "-t", f"{length}", "-i", str(video),
        "-map", "0:a:0", "-af", "volumedetect", "-f", "null", "-",
    ]  # fmt: skip
    done = subprocess.run(command, check=True, capture_output=True, timeout=120, text=True)
    (line,) = [line for line in done.stderr.splitlines() if "mean_volume" in line]
    return float(line.split("mean_volume:")[1].split()[0])


def render(show: SlideshowPlan, folder: Path, rate: FrameRate = FPS_23_976) -> Path:
    assert FFMPEG is not None
    target, work = folder / "show.mov", folder / "work"
    work.mkdir()
    render_slideshow(
        show, target, work, name="Photos", rate=rate, size=SIZE, ffmpeg=FFMPEG,
        context=TaskContext(),
    )  # fmt: skip
    assert list(work.iterdir()) == []  # its parts are gone
    return target


@pytest.mark.integration
@pytest.mark.usefixtures("real_tools")
class TestRender:
    def test_fades_music_and_every_photo_where_its_chapter_is(
        self, tmp_path: Path, photos: list[Path], music: Path
    ) -> None:
        show = plan_of(photos, [3000, 3000, 3000], music=music)
        assert [slide.start_ms for slide in show.slides] == [0, 3000, 5000]
        video = render(show, tmp_path)

        picture, sound = sorted(streams(video), key=lambda s: s["codec_type"] != "video")
        assert picture["codec_name"] == "h264" and picture["pix_fmt"] == "yuv420p"
        assert picture["color_range"] == "tv" and picture["color_space"] == "bt709"
        assert picture["r_frame_rate"] == "24000/1001"
        assert int(str(picture["nb_read_frames"])) == frames_at(7000, FPS_23_976) == 168
        assert sound["codec_name"] == "pcm_s16le"
        assert (sound["sample_rate"], sound["channels"]) == ("48000", 2)
        assert float(str(sound["duration"])) == pytest.approx(7.0, abs=0.05)

        # the chapters: F(0), F(3000), F(5000); half way through the first fade: picture 60
        first, fading, second, third = pictures(video, [0, 60, 72, 120])
        # a 16:9 photo fills the picture; the lying one stands in the middle, turned: green at
        # the top, blue at the bottom, black on both sides; the transparent half is black
        assert near(pixel(first, 320, 180), (192, 0, 0))
        assert near(pixel(first, 20, 20), (192, 0, 0))
        assert near(pixel(second, 320, 60), (0, 160, 0))
        assert near(pixel(second, 320, 300), (0, 0, 192))
        assert near(pixel(second, 40, 180), (0, 0, 0))
        assert near(pixel(third, 160, 180), (255, 255, 0))
        assert near(pixel(third, 480, 180), (0, 0, 0))
        r, g, _ = pixel(fading, 320, 60)  # half way from the red photo to the green top
        assert 40 < r < 150 and 30 < g < 130

        # the two seconds of music go round, and fade out over the last two
        assert loudness_db(video, 3.0, 0.5) == pytest.approx(loudness_db(video, 0.5, 0.5), abs=1)
        assert loudness_db(video, 6.7, 0.3) < loudness_db(video, 3.0, 0.5) - 10

    def test_cuts_without_music_and_cover(self, tmp_path: Path, photos: list[Path]) -> None:
        show = plan_of(photos[:2], [1000, 2000], transition=SlideTransition.CUT, fit=FitMode.COVER)
        video = render(show, tmp_path, FPS_25)
        (picture,) = streams(video)  # no sound
        assert int(str(picture["nb_read_frames"])) == 75
        last_of_first, first_of_second = pictures(video, [24, 25])
        assert near(pixel(last_of_first, 320, 180), (192, 0, 0))
        # covering the 16:9 picture, the standing photo loses its top and bottom only
        assert near(pixel(first_of_second, 20, 20), (0, 160, 0))
        assert near(pixel(first_of_second, 620, 340), (0, 0, 192))

    def test_a_photo_that_cannot_be_read_is_named(self, tmp_path: Path, photos: list[Path]) -> None:
        broken = tmp_path / "cassée.jpg"
        broken.write_bytes(photos[0].read_bytes()[:64])
        show = plan_of([photos[0], broken], [2000, 2000])
        with pytest.raises(BackendError, match="photo 2"):
            render(show, tmp_path)

    def test_a_music_without_sound_is_named(self, tmp_path: Path, photos: list[Path]) -> None:
        silent = tmp_path / "silence.mp3"
        silent.write_bytes(b"not a sound")
        show = plan_of(photos[:1], [2000], music=silent)
        with pytest.raises(BackendError, match=r"silence\.mp3"):
            render(show, tmp_path)

    def test_a_cancellation_stops_it(self, tmp_path: Path, photos: list[Path]) -> None:
        assert FFMPEG is not None
        work = tmp_path / "work"
        work.mkdir()
        with pytest.raises(OperationCancelled):
            render_slideshow(
                plan_of(photos, [3000, 3000, 3000]), tmp_path / "show.mov", work, name="Photos",
                rate=FPS_23_976, size=SIZE, ffmpeg=FFMPEG,
                context=TaskContext(cancel=lambda: True),
            )  # fmt: skip
        assert not (tmp_path / "show.mov").exists()
