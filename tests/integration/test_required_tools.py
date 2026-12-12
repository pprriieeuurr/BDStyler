"""Where the integration tests must run, their tools are there (``BDSTYLER_REQUIRE_INTEGRATION``).

Each integration test skips itself when what it needs is missing — ffmpeg and ffprobe, the
libx264 encoder, the DTS, LPCM and FLAC encoders that make the sources of the tests of a kept
sound, the ``ebur128`` filter that reads the loudness of a written disc, the libbluray protocol,
bdmvkit, udfkit —, which suits a development machine.
The CI job that installs them ("tests-ffmpeg") sets ``BDSTYLER_REQUIRE_INTEGRATION=1``: a missing
tool then fails here, instead of turning the real encodings into skipped tests without a word.
"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess

import pytest

from .audio_keep_support import SOUND_ENCODERS

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.environ.get("BDSTYLER_REQUIRE_INTEGRATION"),
        reason="checked where BDSTYLER_REQUIRE_INTEGRATION is set (the CI job with ffmpeg)",
    ),
]


def ffmpeg_list(option: str) -> str:
    """What ``ffmpeg -encoders``, ``-filters`` or ``-protocols`` prints."""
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


def test_ffmpeg_has_the_encoders_that_make_the_sources_of_the_tests_of_a_kept_sound() -> None:
    # tests/integration/test_audio_keep.py and test_qualification_audio.py (``ffmpeg_with``)
    encoders = ffmpeg_list("-encoders")
    missing = [name for name in SOUND_ENCODERS if f" {name} " not in encoders]
    assert not missing, f"ffmpeg has no encoder: {', '.join(missing)}"


def test_ffmpeg_has_the_meter_that_reads_the_loudness_of_a_written_disc() -> None:
    # tests/integration/test_loudness.py and test_disc_without_qt.py (``loudness_support.meter``,
    # and the measure that the writer itself makes): the ``ebur128`` filter, the one of ffmpeg.
    assert " ebur128 " in ffmpeg_list("-filters")
