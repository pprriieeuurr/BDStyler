"""Where the integration tests must run, their tools are there (``BDSTYLER_REQUIRE_INTEGRATION``).

Each integration test skips itself when what it needs is missing — ffmpeg and ffprobe, the
libx264 encoder, the DTS, LPCM and FLAC encoders that make the sources of the tests of a kept
sound, the ``ebur128`` filter that reads the loudness of a written disc, the dvdsub and dvbsub
encoders that make the sources of the picture subtitles and the decoders, filters and image muxer
that convert them, the SubStation Alpha and WebVTT formats that the tests of the subtitle files
read back, the option of the PGS decoder that shows only the forced subtitles, the libbluray
protocol, the libbluray library itself, bdmvkit, udfkit —, which suits a development machine.
The CI job that installs them ("tests-ffmpeg") sets ``BDSTYLER_REQUIRE_INTEGRATION=1``: a missing
tool then fails here, instead of turning the real encodings into skipped tests without a word.
"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys

import pytest

from .audio_keep_support import SOUND_ENCODERS
from .libbluray_player import find_libbluray

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.environ.get("BDSTYLER_REQUIRE_INTEGRATION"),
        reason="checked where BDSTYLER_REQUIRE_INTEGRATION is set (the CI job with ffmpeg)",
    ),
]


def ffmpeg_list(option: str) -> str:
    """What ``ffmpeg -encoders``, ``-decoders``, ``-muxers``, ``-demuxers``, ``-filters`` or
    ``-protocols`` prints."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    return subprocess.run(
        [ffmpeg, "-hide_banner", option], capture_output=True, text=True, timeout=60, check=True
    ).stdout


def test_ffmpeg_ffprobe_and_the_disc_libraries_are_installed() -> None:
    missing = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]
    missing += [name for name in ("bdmvkit", "udfkit") if importlib.util.find_spec(name) is None]
    assert not missing, f"missing: {', '.join(missing)}"


def test_ffmpeg_encodes_with_libx264_and_reads_blu_rays_with_libbluray() -> None:
    # The conditions of tests/integration/test_disc_pipeline.py, which skips without them.
    assert "libx264" in ffmpeg_list("-encoders")
    assert re.search(r"^\s+bluray$", ffmpeg_list("-protocols"), re.M)


@pytest.mark.skipif(sys.platform == "win32", reason="ffmpeg holds its own libbluray there")
def test_libbluray_can_be_called_by_itself() -> None:
    # tests/integration/test_popup_libbluray.py, which presses the keys of a player in it: the
    # library comes with the ffmpeg of the distribution.
    assert find_libbluray() is not None


def test_ffmpeg_has_the_encoders_that_make_the_sources_of_the_tests_of_a_kept_sound() -> None:
    # tests/integration/test_audio_keep.py and test_qualification_audio.py (``ffmpeg_with``)
    encoders = ffmpeg_list("-encoders")
    missing = [name for name in SOUND_ENCODERS if f" {name} " not in encoders]
    assert not missing, f"ffmpeg has no encoder: {', '.join(missing)}"


def test_ffmpeg_has_the_meter_that_reads_the_loudness_of_a_written_disc() -> None:
    # tests/integration/test_loudness.py and test_disc_without_qt.py (``loudness_support.meter``,
    # and the measure that the writer itself makes): the ``ebur128`` filter, the one of ffmpeg.
    assert " ebur128 " in ffmpeg_list("-filters")


def listed(listing: str, names: tuple[str, ...]) -> list[str]:
    """The ``names`` that a listing of ffmpeg (``-encoders``, ``-decoders``, ``-muxers``,
    ``-filters``: each line has its flags, then the name) does not hold."""
    return [name for name in names if not re.search(rf"^\s+\S+\s+{name}\s", listing, re.M)]


def test_ffmpeg_has_the_encoders_that_make_the_sources_of_the_picture_subtitles() -> None:
    # tests/conftest.py (``bitmap_stream``): a ``dvd_subtitle`` or ``dvb_subtitle`` stream made
    # from cues of ours, which the tests of the conversion of picture subtitles read back.
    missing = listed(ffmpeg_list("-encoders"), ("dvdsub", "dvbsub"))
    assert not missing, f"ffmpeg has no encoder: {', '.join(missing)}"


def test_ffmpeg_has_the_decoders_that_read_the_picture_subtitles() -> None:
    # encoders/sub2video.py reads a ``dvd_subtitle`` or ``dvb_subtitle`` stream with them, and the
    # tests read our own PGS streams back with ffmpeg's ``pgssub``.
    missing = listed(ffmpeg_list("-decoders"), ("dvdsub", "dvbsub", "pgssub"))
    assert not missing, f"ffmpeg has no decoder: {', '.join(missing)}"


def test_ffmpeg_has_the_filters_that_put_a_picture_subtitle_on_the_video() -> None:
    # encoders/sub2video.py (``_chain``: premultiplied scaling and padding, the time base of the
    # file names and the ``setpts`` that keeps the pictures of one moment apart) and the tests
    # that overlay a subtitle track of a clip on its picture.
    names = ("format", "premultiply", "unpremultiply", "scale", "pad", "settb", "setpts", "overlay")
    missing = listed(ffmpeg_list("-filters"), names)
    assert not missing, f"ffmpeg has no filter: {', '.join(missing)}"


def test_ffmpeg_writes_the_pictures_of_a_subtitle_track_as_png_files() -> None:
    # encoders/sub2video.py: one PNG file per picture (the ``png`` encoder, the ``image2`` muxer).
    assert not listed(ffmpeg_list("-encoders"), ("png",)), "ffmpeg has no png encoder"
    assert not listed(ffmpeg_list("-muxers"), ("image2",)), "ffmpeg has no image2 muxer"


def test_ffmpeg_writes_and_reads_the_sup_files_that_the_tests_judge_the_pgs_streams_with() -> None:
    # ``subtitle_support.pgs_stream`` takes a track out of a clip with ``-f sup``, and the tests of
    # the PGS streams give ffmpeg's decoder a ``.sup`` file to read (``-f sup -i``).
    assert not listed(ffmpeg_list("-muxers"), ("sup",)), "ffmpeg has no sup muxer"
    assert not listed(ffmpeg_list("-demuxers"), ("sup",)), "ffmpeg has no sup demuxer"


def test_ffmpeg_has_the_subtitle_formats_that_the_tests_of_the_subtitle_files_use() -> None:
    # tests/integration/test_subtitle_formats_real.py: an ASS stream put in a Matroska file (the
    # ``ass`` encoder), taken out as it is (the ``ass`` muxer) and converted to SRT (the ``srt``
    # encoder and muxer) to compare what BDStyler reads with what ffmpeg makes of it, and a WebVTT
    # file that ffmpeg reads (the ``webvtt`` demuxer). The ``ass`` muxer is also the compilation's:
    # a track that keeps the styles of an ASS stream has it written as it is
    # (``extraction_command(..., styled=...)``: ``-c:s copy -f ass``), so the ffmpeg of the
    # application (the Android build too) must have it.
    assert not listed(ffmpeg_list("-encoders"), ("ass", "srt")), "ffmpeg has no ass or srt encoder"
    assert not listed(ffmpeg_list("-muxers"), ("ass", "srt")), "ffmpeg has no ass or srt muxer"
    assert not listed(ffmpeg_list("-demuxers"), ("ass", "webvtt")), (
        "ffmpeg has no ass or webvtt demuxer"
    )


def test_ffmpeg_s_pgs_decoder_has_the_option_that_shows_only_the_forced_subtitles() -> None:
    # tests/bdmv/test_pgs_forced.py and tests/integration/test_subtitle_forced.py judge the forced
    # flag of the streams that BDStyler writes with the ``forced_subs_only`` option of the
    # ``pgssub`` decoder: with it, only the objects that are flagged are shown.
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    help_text = subprocess.run(
        [ffmpeg, "-hide_banner", "-h", "decoder=pgssub"],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    ).stdout
    assert "forced_subs_only" in help_text, "ffmpeg's pgssub decoder has no forced_subs_only"
