"""BDMV folder writer based on the optional ``bdmvkit`` library.

``bdmvkit`` (LGPL-3.0-or-later, pure Python, no dependency) is young and its API is declared
experimental: this module (and :mod:`bdstyler.bdmv.disc_720`, for what a 720 disc needs that
``bdmvkit`` hides) is the **only** place that knows it, and it imports it *on demand* (the rest
of the application runs without it). The results of the spike that validated this
choice, its limits and the hardware risks are in docs/SPIKE_BDMVKIT.md.

Steps of :meth:`BdmvkitWriter.write`:

1. preliminary checks (requirements, supported plan, sources and images present, empty output)
   and analysis of the sources (``ffprobe``: video and audio streams, video duration, which
   every chapter must precede);
2. encoding of each movie into a compliant ``.m2ts`` clip (ffmpeg + x264 "bluray-compat"),
   or copy of its video as it is, examined then (see below);
3. adding the movies and the menus to ``bdmvkit.Disc``, then writing the folder (playlists,
   clip infos, ``index.bdmv``, ``MovieObject.bdmv``, IG streams of the menus, their pictures cut
   to fit packets: :mod:`bdstyler.bdmv.bounded_graphics`);
4. **ATS correction** of each clip (:mod:`bdstyler.bdmv.ats`): ffmpeg writes arrival time
   stamps unrelated to time. In the same pass, a sound that starts just before the first picture
   is delayed to start with it (:mod:`bdstyler.bdmv.early_sound`), or libbluray drops its start;
   then the clips of the menus have their IG stream declared as data in their PMT
   (:mod:`bdstyler.bdmv.psi`), without which Kodi waits for a sound that never comes.

Step 2 does not call ``bdmvkit.encode.encode_clip`` (a blocking ``subprocess.run``, without
progress): :func:`_clip_command` builds **the same command** — same filters, x264 settings and
PIDs, from the functions of ``bdmvkit.encode``; a test checks this on the pinned version —
and :func:`~bdstyler.encoders.ffmpeg.run_ffmpeg` runs it: real progress for each movie and
immediate stop of ffmpeg on cancellation. Intended differences: the streams are designated
by their absolute index (``0:2``, the one from the analysis) and not by their rank (``0:a:1``),
which rules out cover images; the filters that the plan asks for before the fit filter, the
deinterlacer of an interlaced source (:mod:`bdstyler.bdmv.video_chain`); and a picture whose
pixels are not square (a copy of a DVD, HDV), first given the shape it is shown with
(:data:`_SQUARE_PIXELS`), which ``fit_filter`` alone does not do: it fits the pixels it counts,
then declares them square.

The chapters of an encoded movie go on key frames of the clip: each on the picture that the
chapter editor shows at its instant, which ffmpeg is asked for, and placed as the encoding
places it (:meth:`BdmvkitWriter._on_shown_pictures`). The instant alone would not do: kept in
milliseconds, it can fall just after its picture, and the disc can run at another rate than the
video, or the video start late.

Encoding of the movies (``DiscPlan.video_quality``): the standard one is bdmvkit's, at constant
quality (CRF 19); "high" lowers the CRF to 17 and changes nothing else (preset, x264 Blu-ray
settings, peak rate and buffer); "fit to disc" gives each movie the average rate that fills the
disc (``encode.video_args(bitrate=…)``): what the sound, the subtitles, the menus and the files
leave of it, shared by time — the computation of ``bdmvkit.plan.plan_disc``, which a test
compares —, computed again when writing from the lengths that the analysis of the sources
measures. A draft is encoded as such, whatever the encoding asked.

Copy of the video (``TitlePlan.copy_video``, **experimental**): the clip is made by the same
command, the picture copied as it is (``-c:v copy``) instead of fitted and encoded, its sound and
its subtitles as for an encoding. The clip made, :func:`~bdstyler.bdmv.video_copy.scan_video`
reads its video stream: if :func:`~bdstyler.bdmv.video_copy.copy_problems` finds what keeps it
off the disc, judged by the row of :mod:`bdstyler.bdmv.copy_rules` that is the format and the
rate of the disc, or if two chapters would fall on the same key picture
(:func:`~bdstyler.bdmv.video_copy.align_chapters`), the clip is deleted and the video encoded
after all, with a warning — and, if the copy could have been forced, a second one that says how.
A chapter goes on an IDR picture or, in a video of open GOPs (x264's ``open-gop``), on the I
picture that opens a GOP, where a decoder can start when the picture carries a recovery point SEI
message and the parameter sets (what an encoder that writes them in the header of a Matroska or
an MP4 file does for its IDR pictures only). When two chapters would meet and some of those
pictures lack the sets, and nothing keeps the copy from the disc at the level of a forced copy
(the format of the picture, the start of the clip), the clip is made a second time with the sets
written once ahead of each key picture (:meth:`BdmvkitWriter._repeat_parameter_sets`), and kept if
its examination finds nothing else changed. A copy that is not forced, and that the checks that a
forced copy skips refuse (the HRD, the slices…), is made a second time all the same: the second
copy tells whether forcing would keep it, and the title is encoded after it.
A video that its file says to turn, as a phone records upright or upside down
(:func:`~bdstyler.encoders.ffprobe.probe_rotation`), is never copied: a copy takes the pictures as
they are stored. A forced copy of it stops the compilation before anything is made; any other is
encoded, which turns the pictures, with the warning of a refused copy.
A **forced** copy (``TitlePlan.copy_unchecked``) is the user's order not to encode this video:
the clip is only held to the format that the disc declares for it, what it still fails of the
checks of a copy is told in a warning (the checks that it skipped), and a copy that cannot go
onto the disc stops the compilation with the reasons, instead of an encoding of hours that the
user did not ask for. A forced copy of a film that starts on an I picture that is not an IDR
picture (a film cut in an open GOP) has that picture made an IDR picture, nothing encoded again
(:func:`~bdstyler.bdmv.idr_start.make_first_picture_idr`, :meth:`BdmvkitWriter._start_on_idr`):
after the clip is made, before the correction of the arrival times, which comes last; the clip
is then examined again and goes on as any other. A film whose first picture lacks the parameter
sets (a Matroska or MP4 file keeps them in its header) is copied a second time first, with the
sets written ahead of its key pictures. Where the module refuses, the copy is refused with its
reason; where it only could be, a copy that is not forced is told that forcing it would keep it
(:class:`_Refused`). The copies are made first: "fit to disc" then shares among the movies
to encode what the copies leave, as measured. A draft copies too (a copy is quicker than any
encoding).

Subtitles: each track of the plan arrives either as an already produced PGS stream (``.sup``
in the images folder, rendered from a text by ``core.pipeline``), or as a PGS stream of the
source. The latter is not taken straight from the video: ffmpeg would put each packet of the
source into one PES packet, and Matroska keeps a whole display set in a packet, without a DTS,
which a set-top player did not show (docs/QUALIFICATION.md, C11 on a Panasonic DP-UB150). It is
extracted into a ``.sup`` file of the working folder, one read of the video for all its PGS
tracks, and written again by :func:`~bdstyler.bdmv.pgs.rewrite_pgs`: the same pictures at the
same instants, one segment per PES packet, bounded, with the timestamps of the decoder model
(:meth:`BdmvkitWriter._own_subtitles`), which is also where the time offset of such a track is
applied, one file per stream and offset (:func:`~bdstyler.bdmv.pgs_offset.shift_sets`). A video
copied with its picture after the start of its clip takes a second file of each track, timed
from that picture, where its playlist starts; the screens that the negative offset of a drawn track
takes before it are reported (:meth:`BdmvkitWriter._drawn_for_a_copy`). Both kinds
are then multiplexed as is (``-c:s copy``) with the PID the playlists give them. The sound track
and the subtitles chosen in a menu are kept by the disc, which ``bdmvkit`` alone does not do: its
navigation is completed while step 3 runs, and copies of PlayLists that list a chosen track first
are added to the disc, for the players that play or show the first track listed whatever number
is asked for (:mod:`bdstyler.bdmv.stream_memory`).

Music of a menu (``MenuPlan.music``, **experimental**): ``bdmvkit`` makes the clip of the menu as
long as the sound file it is given (its first audio track, encoded in AC-3 stereo), its picture
held all along, and the object of the menu plays it again from its start for as long as the menu
is shown; a silent menu stays a clip of one second whose last picture is held. A player starts a
PlayList again with a moment of black: the clip plays the music several times in a row, so that
it lasts at least :data:`MUSIC_AT_LEAST_S` (5 minutes), from a file of the working folder
(:meth:`BdmvkitWriter._looped_music`). And the button chosen stays chosen when the clip starts
again (:mod:`bdstyler.bdmv.kept_selection`). The length of each music is measured before
anything is encoded (:meth:`BdmvkitWriter._measured_music`), by decoding it: the header of a
file can misstate it. The clip is encoded by ``bdmvkit`` in step 3, without progress: about a
quarter of its length on the development machine (75 s for 5 minutes), which the message of
that step announces.

Since 2.8.0 a length can be chosen for that clip (``MenuPlan.length_s``): the music is then
repeated and cut there, instead of played a whole number of times. And the music can fade in at the
start of the clip and out at its end (``MenuPlan.fade_in_s``, ``fade_out_s``), once for the clip,
not at each repetition. One helper says how long the clip of a menu lasts (:func:`clip_seconds`).

A video behind a menu (``MenuPlan.video``, since 2.8.0, **experimental**): ``bdmvkit`` fits a video
into the frame but lays nothing over it, so the clip of such a menu is made by
:mod:`bdstyler.bdmv.video_menu`, on the disc of ``bdmvkit`` for a 1080 disc and by
:mod:`bdstyler.bdmv.disc_720` for a 720 one, with progress, and a cancellation stops it. ``bdmvkit``
is given the video as the background of that menu, so that its PlayList plays again and again, as
with a music; the sound of the video is not used, only the music of the menu. The video is measured
with its music, before anything is encoded (:meth:`BdmvkitWriter._measured_videos`).

End of a menu (``MenuPlan.end``, since 2.13.0, **experimental**, tried on no player): a menu that
ends once it has been shown for its length is given to ``bdmvkit`` with a loop count of 1 and an
end action, its clip then playing once; what ``bdmvkit`` does not do of it is completed by
:mod:`bdstyler.bdmv.menu_end`.

Pop-up menu of a movie (``TitlePlan.popup``, **experimental**): ``bdmvkit`` can multiplex one at
the start of the clip of the movie, which only a player that has read that start then shows.
BDStyler makes it a small clip of its own that the player reads before the movie starts, and that
the PlayLists of the movie name (:mod:`bdstyler.bdmv.popup`): its pictures are read and coded in
step 1, its buttons declared to the navigation in step 3, its files added last, for a 720 disc as
for a 1080 one.

Writing the folder (step 3: encoding the menus, reading the clips) remains a blocking call of
``bdmvkit`` for a 1080 disc: a cancellation requested during this step takes effect at its end, but
for the clips of the menus with a video behind them, which it stops.
It reads the program map table of each clip whole, that of a movie with many tracks running over
several packets (:mod:`bdstyler.bdmv.program_map`).

A 720 disc (``DiscPlan.video_format``, **experimental**, never tried on a player): ``bdmvkit``
0.8.0 writes it only below its ``Disc`` façade, which is 1080 only. This module fills the façade
as it does for any disc (the movies come from :func:`_clip_command`, which fits and codes them
for 1280×720), and :mod:`bdstyler.bdmv.disc_720` — the other module that knows ``bdmvkit``, and
the only one that knows its 720 side — writes the folder from there: the menus (cancelable, with
progress, unlike the façade) and the files. Everything else, the hooks and the correction of the
arrival times included, is what a 1080 disc goes through.

A forced copy beyond the standard (**experimental**, never tried on a player): 1080p at 50 or
59.94 pictures a second on a 1080 disc (``TitlePlan.video_rate``), or progressive pictures at 25
or 29.97 on a disc at that rate (``TitlePlan.declared_progressive``). Its clip is examined at its
own rate (:meth:`DiscPlan.rate_of`), and its title is added to the façade declared 1080p at that
rate (:mod:`bdstyler.bdmv.off_standard` lets ``bdmvkit`` take it while the disc is written), so
are its clip information, its PlayList and the video of its pop-up menu; the other titles and the
menus keep the disc's, and so does ``index.bdmv``, which would take the first title's. A title of
progressive pictures is declared so only if its copied clip says that they are coded so: a source
that turns out to be PsF (its header unread by the analysis) keeps the disc's 1080i.

An AVCHD disc (``DiscType.DVD5`` or ``DVD9``, **experimental**, never tried on a player): the
movies and the menus are encoded at the rates of a DVD, the sound is AC-3 or LPCM (the plan
converts a DTS), the pop-up clips arrive slower, and, last of all, the folder is made an AVCHD one
(:mod:`bdstyler.bdmv.avchd`). It takes no video at 50 or 59.94; a forced copy of progressive
pictures at 25 or 29.97 goes onto it as onto a Blu-ray disc.

Known limits of ``bdmvkit`` 0.8.0, reported by :meth:`BdmvkitWriter.unsupported`: a 1080 disc has
the frame rates 23.976, 25 and 29.97 and 1920×1080 menus; a 720 disc has 23.976, 50 and 59.94 and
1280×720 menus (it copies a 1280×720 video as a 1080 disc copies its own formats,
:mod:`bdstyler.bdmv.copy_rules`).
"""

from __future__ import annotations

import importlib
import itertools
import math
import shutil
import tempfile
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import nullcontext
from dataclasses import dataclass, field, replace
from fractions import Fraction
from functools import partial
from pathlib import Path
from typing import Any, NamedTuple

from bdstyler.bdmv import avchd, disc_720, menu_end, video_menu
from bdstyler.bdmv.ats import AtsError, rewrite_ats
from bdstyler.bdmv.audio_chain import (
    AC3_STEREO_BPS,
    audio_bps,
    changed_sound,
    core_bps,
    core_channels,
    declared_track,
    lpcm_args,
)
from bdstyler.bdmv.backend import WriteOptions, WriteResult
from bdstyler.bdmv.bounded_graphics import bounded_graphics
from bdstyler.bdmv.early_sound import delay_sound, early_sound
from bdstyler.bdmv.field_pairs import field_pairs_problem, join_field_pairs
from bdstyler.bdmv.idr_start import (
    IdrStartRefused,
    IdrStartResult,
    first_picture_refusal,
    make_first_picture_idr,
)
from bdstyler.bdmv.kept_selection import kept_selection
from bdstyler.bdmv.kit_consoles import hide_consoles
from bdstyler.bdmv.language_choices import DiscLanguages
from bdstyler.bdmv.loudness import volume_filter
from bdstyler.bdmv.off_standard import (
    PROGRESSIVE_CODES,
    VIDEO_CODES,
    declare_in_index,
    declared_rates,
    progressive_key,
)
from bdstyler.bdmv.pgs import PgsError, first_time, rewrite_pgs
from bdstyler.bdmv.pgs_offset import lost_note, shifted_suffix
from bdstyler.bdmv.plan import (
    AVCHD_MENU_VIDEO_BPS,
    MENU_VIDEO_BPS,
    AudioPlan,
    ButtonPlan,
    Destination,
    DestinationKind,
    DiscPlan,
    MenuPlan,
    SubtitlePlan,
    TitlePlan,
    forced_copy_hint,
    forced_copy_impossible,
)
from bdstyler.bdmv.popup import (
    PopupFiles,
    clip_bytes,
    declare_buttons,
    popup_files,
    read_popups,
    write_popups,
)
from bdstyler.bdmv.popup_stream import PopupPage
from bdstyler.bdmv.program_map import whole_program_maps
from bdstyler.bdmv.psi import PsiError, declare_menu_streams
from bdstyler.bdmv.resume import over_a_movie, resumable
from bdstyler.bdmv.slideshow_clip import render_slideshow
from bdstyler.bdmv.stream_memory import Relisted, remembered_streams
from bdstyler.bdmv.title_sequences import played_in_turn, starting
from bdstyler.bdmv.truehd import CORE_PID, TrueHdError, interleave, truehd_tracks
from bdstyler.bdmv.video_chain import coding_args, picture_graph, square_pixels
from bdstyler.bdmv.video_copy import (
    ChapterAlignment,
    VideoCopyError,
    VideoScan,
    align_chapters,
    copy_problems,
    repeat_problem,
    scan_after_idr_start,
    scan_video,
)
from bdstyler.bdmv.writer_loudness import measure_all
from bdstyler.encoders.ffmpeg import (
    FfmpegError,
    PictureTimes,
    pgs_extraction_command,
    picture_times,
    run_ffmpeg,
    sound_length,
)
from bdstyler.encoders.ffprobe import (
    FileStarts,
    MenuVideo,
    PictureDelay,
    ProbeError,
    file_starts,
    has_own_clock,
    key_lead_s,
    late_sound_probing,
    probe_delay,
    probe_media,
    probe_menu_video,
    probe_rotation,
    probe_sound,
    sounds_of_unknown_rate,
    truehd_cores,
)
from bdstyler.encoders.runner import ProcessTimeout
from bdstyler.encoders.tools import SERVICE_NAME, SOUND_INPUT, TOOL_HINT, lacks_libx264
from bdstyler.files import remove_tree
from bdstyler.i18n import join_list, tr, tr_noop, trn
from bdstyler.models import DiscType, MediaInfo, Menu, VideoFormat, VideoQuality
from bdstyler.tasks import (
    BackendError,
    BackendUnavailableError,
    CancelCheck,
    ProgressCallback,
    TaskContext,
    ToolError,
    UnsupportedPlanError,
)

__all__ = [
    "MUSIC_AT_LEAST_S",
    "VIDEO_AT_MOST_S",
    "BdmvkitWriter",
    "clip_seconds",
    "fold_room",
    "max_video_bps",
    "menu_room",
    "music_plays",
    "video_menu_estimate",
]

#: Frame rates accepted by ``Disc.add_title`` of bdmvkit 0.8.0 (1080 disc only).
_SUPPORTED_RATES = frozenset({(24000, 1001), (25, 1), (30000, 1001)})
_MENU_SIZE = (1920, 1080)
#: What bounds the size of a clip (bdmvkit 0.8.0, checked by a test): video at most 40 Mbit/s
#: with a 30 Mbit buffer (``formats.MAX_VIDEO_BPS``, ``VBV_BUFFER``); the transport stream's
#: share (``plan.MUX_OVERHEAD``). What the sound takes: ``audio_chain.audio_bps``.
_MAX_VIDEO_BPS = 40_000_000
_VBV_BITS = 30_000_000
_MUX_OVERHEAD = 1.08
#: Least peak rate that the sound of a movie may leave to its picture: with less, the movie is not
#: written (it would be a picture of a few Mbit/s a second, however long the disc is).
_MIN_VIDEO_PEAK_BPS = 4_000_000
#: A subtitle track read this long (s) or more before the pictures and the sounds: ffmpeg, which
#: up to 7.1 counts from the track then, takes their first packet, more than 10 s later
#: (``-dts_delta_threshold``), for a jump of the clock and moves it back.
_CLOCK_JUMP_S = 9.0
#: Room allowed for what has no rate of its own: a subtitle stream (real ones stay far below),
#: a menu clip (one second of picture and its buttons), the navigation files of a movie, and
#: those of the disc with its file system.
_SUBTITLE_BPS = 256_000
_MENU_BYTES = 32_000_000
#: The picture of a menu with music, held as long as its clip lasts and encoded at constant
#: quality, a key frame a second: measured from 0.1 Mbit/s (a plain color) to 2 Mbit/s (a
#: detailed drawing) with bdmvkit 0.8.0. Only a picture of pure noise takes more (18 Mbit/s).
_MENU_PICTURE_BPS = 8_000_000
#: Shortest clip of a menu with music (s): its music played as many times in a row as it takes.
#: The object of the menu plays the clip again once it has ended, and a player starts it again
#: with a moment of black (docs/QUALIFICATION.md §5, test H2): the longer the clip, the rarer.
MUSIC_AT_LEAST_S = 300.0
#: The longest that a video background alone makes the automatic clip of its menu (s): a longer
#: video is cut there. Also what an estimate counts for a video whose length is not known.
VIDEO_AT_MOST_S = 600.0
#: A music whose decoded length is within this of what its header says is taken as long as the
#: header says (s): ffprobe gives whole milliseconds, and counting at 48 kHz rounds by a sample.
_SAME_LENGTH_S = 0.002
#: A music whose header says a length further than this from the decoded one (s) is not given as
#: it is to ``bdmvkit``, which makes the clip of a still menu as long as the header says.
_HEADER_OFF_S = 0.5
#: The music of a menu as the disc plays it: its samples one after another, at 48 kHz. ``-t``
#: counts the times of the source, which can start late or have holes, and would cut the sound
#: that is left of them; a WAV of a DSD rate (705 600 Hz) cannot go into FLAC either.
_AS_PLAYED = ("asetpts=N/SR/TB", "aresample=48000")
#: The part of the progress bar that the measure of the musics takes: they are decoded, about 10 s
#: for an hour of sound on the development machine.
_MUSIC_SHARE = 0.01
#: What making the video of a slideshow costs the progress bar, in seconds of movie encoded for
#: each second of the show (its photos are composed and encoded at a fast preset, then again with
#: the movies).
_SLIDESHOW_COST = 0.25
_TITLE_FILES_BYTES = 2_000_000
_DISC_FILES_BYTES = 16_000_000
#: "Fit to disc", as ``bdmvkit.plan`` 0.8.0 computes it (checked by a test): the bytes of each disc
#: (25.025 and 50.05 GB), the share kept for the encoder missing its average, the most the
#: transport stream carries (the video of a movie leaves its sound room in it).
_DISC_BYTES = {
    DiscType.BD25: 25_025_000_000,
    DiscType.BD50: 50_050_000_000,
    # a DVD, which bdmvkit does not plan (EXPERIMENTAL, AVCHD): its own rates are those of
    # :mod:`bdstyler.bdmv.avchd`
    DiscType.DVD5: 4_700_000_000,
    DiscType.DVD9: 8_540_000_000,
}
_RESERVE = 0.03
_MAX_TS_BPS = 48_000_000
#: With AC-3 sounds alone, the picture of a movie has 40 Mbit/s while they take no more than
#: this (nine of 640 kbit/s): the stream holds both, its packet headers taking less than the 8 %
#: of the estimate. Past it, the picture has what the sounds leave.
_AC3_BESIDE_40_BPS = 9 * 640_000
#: The samples that ffmpeg's AC-3 encoder starts ahead of its input (its priming): cut from the
#: input of the core of a TrueHD, so that the core starts with its TrueHD.
_AC3_PRIMING = 256
#: Constant quality of the "high" encoding (bdmvkit's, the standard one: 19).
_HIGH_CRF = "17"
#: Shares of the overall progress: encoding of the movies (in proportion to their duration), then
#: writing of the folder, then ATS correction. A copy that is refused once its clip is examined
#: brings an encoding that these shares did not hold: :class:`_ClipsBar` plans the bar again.
_ENCODE_SHARE = 0.80
_DISC_SHARE = 0.92
#: Cost of a copy for the progress, against an encoding of the same length (ffmpeg copies the
#: picture and encodes the sound, then the clip is read again to be examined), and the share of
#: it that ffmpeg takes.
_COPY_COST = 0.1
_COPY_MUX_SHARE = 0.5
#: Cost, against an encoding of the same length, of making the first picture of a copied video an
#: IDR picture (the clip is read and written once: about a second for 40 to 70 MB where the whole
#: video is numbered again, which is the usual case, several times quicker where an IDR picture
#: follows soon; and the pictures of its first seconds are decoded to be compared, some ten
#: seconds whatever the length), of the examination of the new clip with it; and the share of that
#: cost that the module's own work has (the examination the rest). Measured, it is the right size
#: for the worst case and generous for the others.
_IDR_COST = 0.05
_IDR_WORK_SHARE = 0.75
#: Cost, against an encoding of the same length, of folding the AC-3 core of a TrueHD into its
#: track: the clip is read and written once more (:func:`~bdstyler.bdmv.truehd.interleave`).
_FOLD_COST = 0.05
#: Smallest move of a chapter worth a word to the user (s).
_SHIFT_NOTED = 0.001
#: The picture that the chapter editor shows at an instant is the first one at or after it. Farther
#: after it than this (s), or than a picture and a half of the video when that is more, it is not
#: the picture that shows at the instant (a video with a hole, or with pictures held for a long
#: time) and the chapter is left at its instant.
_NEARBY_S = 0.25
#: What asking ffmpeg for the picture of one chapter may take (s): it decodes from a few seconds
#: before it, or from further back in a file where it cannot be sure of where it lands.
_CHAPTER_TIMEOUT_S = 600.0
#: The bitstream filters of the second copy of a clip whose key pictures lack the parameter sets
#: (:meth:`BdmvkitWriter._repeat_parameter_sets`): the stream in the byte stream form that the
#: other two need (a Matroska or MP4 file keeps its pictures in another; one in the byte stream
#: form passes through), then what stands ahead of the pictures taken out: the access unit
#: delimiters (the muxer puts them back, first in each picture) and the SPS and PPS that the first
#: filter, or the stream, put there (a picture with an SEI message ahead of its slices gets them
#: behind the message; ``dump_extra`` would write them again ahead of it, and the picture would
#: carry them twice), and last the sets of the header of the stream (the extradata of the codec),
#: written once ahead of every key picture. Measured with ffmpeg 9.0.2 on x264 streams with an
#: open GOP, from Matroska, MP4 and transport stream files, with or without delimiters, repeated
#: headers, a picture timing message ahead of every picture (``pic-struct``) and a buffering period
#: message ahead of the key pictures: one SPS and one PPS ahead of each key picture and of no other
#: picture, the data of the pictures the same bytes. A set that the stream carries only in its
#: pictures, and that the header lacks (the header of a transport stream is what ffmpeg read at its
#: start), would be gone: :func:`~bdstyler.bdmv.video_copy.repeat_problem` refuses a second copy
#: that has lost one of the first.
_REPEAT_HEADERS = "h264_mp4toannexb,filter_units=remove_types=7|8|9,dump_extra=freq=keyframe"
#: Filter put before ``encode.fit_filter``: a picture whose pixels are not square (a 16:9 DVD is
#: 720 × 576 pixels 64:45 wide, HDV 1440 × 1080 pixels 4:3 wide) is scaled, in one step, to the
#: size its *display* aspect takes in the frame, with square pixels; ``fit_filter`` then finds it
#: fitted and only pads it. Without it, the fit keeps the shape of the pixel grid and declares
#: its pixels square: a 16:9 DVD filled 1350 × 1080 of the frame. A picture with square pixels,
#: or pixels of an unknown shape (``sar`` is then 1), keeps its size: the filter does nothing.
#: This one is for the 1920 × 1080 frame; a 720 disc has its own in the frame of 1280 × 720
#: (:func:`~bdstyler.bdmv.video_chain.square_pixels`, which makes both).
_SQUARE_PIXELS = square_pixels((1920, 1080))
#: Silence source: track requested for a file without sound (as ``encode_clip`` does).
_SILENCE = ("-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000")
_DRAFT_WARNING = tr_noop(
    "Mode brouillon : vidéo encodée en profil Baseline, NON conforme Blu-ray — ne pas graver."
)


def _work_dir_left(folder: Path | None) -> str:
    """The warning about a work folder that could not be removed."""
    return tr(
        "Le dossier de travail « {folder} » n'a pas pu être effacé : supprimez-le "
        "vous-même (il n'entre pas dans l'image ISO)."
    ).format(folder=folder)


def _action(destination: Destination, slugs: dict[int, str]) -> str:
    """Plan destination → bdmvkit action string (``title:1``, ``menu:m1``, ``resume``…)."""
    if destination.kind is DestinationKind.TITLE:
        return f"title:{destination.number}"
    if destination.kind is DestinationKind.CHAPTER:
        return f"chapter:{destination.number}:{destination.chapter}"
    if destination.kind is DestinationKind.MENU:
        return f"menu:{slugs[destination.number]}"
    if destination.kind is DestinationKind.RESUME:
        return "resume"
    return "stop"


def _button_arguments(
    button: ButtonPlan, slugs: dict[int, str], languages: DiscLanguages | None = None
) -> tuple[str | None, int | None, int | None]:
    """(action, audio, subtitles) of a ``MenuButton``: bdmvkit executes *one* jump, preceded by
    the settings; without a jump, a setting itself becomes the action (the button stays in the
    menu). The jump of a button that plays several titles in turn carries their list
    (:func:`~bdstyler.bdmv.title_sequences.starting`); the action of one that chooses a language
    carries it (``languages``: those of the disc).
    """
    action: str | None = None
    audio, subtitle = button.audio, button.subtitle
    if button.jump is not None:
        action = starting(_action(button.jump, slugs), button.sequence)
    elif audio is not None:
        action, audio = f"audio:{audio}", None
    elif subtitle is not None:
        action = "subtitle:off" if subtitle == 0 else f"subtitle:{subtitle}"
        subtitle = None
    languages = languages or DiscLanguages()
    action = languages.choosing(action, button.audio_language, button.subtitle_language)
    return action, audio, subtitle


def _turned_reason(degrees: int) -> str:
    """Why a video that its file says to turn by ``degrees`` cannot be copied."""
    return tr("vidéo tournée de {degrees}°, qu'une copie ne redresse pas").format(
        degrees=abs(degrees)
    )


def _own_rate_allowed(plan: DiscPlan, title: TitlePlan) -> bool:
    """A title is declared beyond the standard only as a copy that the user forces, onto a 1080
    disc: at a rate of its own (``TitlePlan.video_rate``), one of the two beyond the standard, or
    as 1080p at the disc's own rate of 25 or 29.97 (``TitlePlan.declared_progressive``).
    """
    forced = plan.video_format is VideoFormat.HD_1080 and title.copy_video and title.copy_unchecked
    if title.declared_progressive:
        return forced and title.video_rate is None and plan.frame_rate in PROGRESSIVE_CODES
    return forced and title.video_rate in VIDEO_CODES


def _popup_files(
    disc: Any,
    formats: Any,
    plan: DiscPlan,
    pages: Mapping[int, PopupPage],
    relisted: Relisted,
) -> list[PopupFiles]:
    """The pop-up menus of ``disc``, which has just been written, within the contexts that complete
    its navigation: their buttons run what those of its menus run.
    """
    if not pages:
        return []
    kit_nav = importlib.import_module("bdmvkit.nav")
    navigation = kit_nav.Navigation(disc.program(play_all=False))
    if plan.resumes:
        navigation = over_a_movie(navigation)
    rate = (plan.frame_rate.numerator, plan.frame_rate.denominator)
    video = disc_720.VIDEO if plan.video_format is VideoFormat.HD_720 else "1080"
    return popup_files(navigation, plan, pages, relisted, formats.video_codes(rate, video)[1])


def _navigation(button: ButtonPlan) -> dict[str, str]:
    """Neighbors of a button; "does not move" is written by designating the button itself."""
    neighbors = button.neighbors
    return {
        "up": neighbors.up or button.id,
        "down": neighbors.down or button.id,
        "left": neighbors.left or button.id,
        "right": neighbors.right or button.id,
    }


@dataclass(frozen=True, slots=True)
class _ClipTrack:
    """Clip audio track: source stream (absolute index; ``None``: silence), codec, channels, the
    rate asked of the AC-3 encoder (bit/s; ``None``: its own), the rate and the depth of an LPCM
    track, and the gain (dB) that brings an encoded sound to the loudness of the disc, from its
    measure (:mod:`bdstyler.bdmv.writer_loudness`; ``None``: none).
    """

    stream: int | None
    codec: str  # "ac3", "lpcm" or "copy" (stream copied as is: AC-3, DTS or TrueHD)
    channels: int
    bit_rate: int | None = None
    sample_rate: int = 48_000
    bit_depth: int = 16
    gain_db: float | None = None
    #: A TrueHD copied: the channels and the rate of the AC-3 core made from it.
    core: tuple[int, int] | None = None
    #: The TrueHD stream whose PID holds ``stream``, the AC-3 core of a Blu-ray stream, read as
    #: well: ffmpeg can give nothing of a core that it reads alone
    #: (:func:`~bdstyler.encoders.ffprobe.truehd_cores`).
    companion: int | None = None


@dataclass(frozen=True, slots=True)
class _ClipSubtitle:
    """Subtitle track of a clip: produced ``.sup`` stream, or PGS stream of the source (which
    :meth:`BdmvkitWriter._own_subtitles` turns into a ``.sup`` stream before any clip is made).
    """

    sup: Path | None = None
    stream: int | None = None
    #: With ``stream``: how much later (earlier, if negative) its screens are shown (ms).
    offset_ms: int = 0
    #: What ``sup`` is for a copy of the video, when its playlist starts after the clip does.
    copy_sup: Path | None = None


class _OwnSubtitles(NamedTuple):
    """What :meth:`BdmvkitWriter._own_subtitles` makes of the subtitle tracks of a movie."""

    job: _ClipJob
    #: The warnings of the screens that an offset took out of the video, encoded (the tracks
    #: copied from the source: what an offset takes out of a drawn track, the pipeline says)...
    lost: list[str]
    #: ...and copied, its playlist starting on its first picture (the drawn tracks too).
    lost_if_copied: list[str]


@dataclass(frozen=True, slots=True)
class _ClipJob:
    """What the analysis of the sources teaches us to encode a movie."""

    title: TitlePlan
    video_stream: int  # absolute index of the video stream (never a cover image)
    tracks: tuple[_ClipTrack, ...]
    duration_s: float  # video duration: with tail_s, it sets the end of the clip
    subtitles: tuple[_ClipSubtitle, ...] = ()
    video_bps: int | None = None  # average video rate ("fit to disc"); None: constant quality
    copy: bool = False  # the video copied as it is (``TitlePlan.copy_video``), not encoded
    #: Degrees that the file says to turn a video that is to be copied, the copy not forced
    #: (:meth:`BdmvkitWriter._clip_jobs`); 0: none. The title is then encoded, which turns it.
    turned: int = 0
    #: What the clip lasts after ``duration_s``: the time by which its picture comes late
    #: (:func:`_late_picture`), so that its end is not cut.
    tail_s: float = 0.0
    #: What a chapter time of the editor is moved by to fall on the same picture of the clip,
    #: encoded or copied (:func:`_on_clip_clock`).
    encode_shift_s: float = 0.0
    copy_shift_s: float = 0.0
    #: The chapter times of the editor, once those of ``title`` are on the clock of the clip
    #: (:func:`_on_clip_clock`); empty when they are the same.
    editor_chapters: tuple[float, ...] = ()
    #: The picture comes after the start of the clip: the encoding first moves its times so that
    #: its first picture falls on a whole picture (:func:`~bdstyler.bdmv.video_chain.pre_filters`).
    late: bool = False
    #: What a time of the chapter editor is added to, to be one of the clip before that move
    #: (:attr:`~bdstyler.encoders.ffprobe.PictureDelay.editor_s`).
    editor_s: float = 0.0
    #: When the picture comes after the start of the clip (s),
    #: :attr:`~bdstyler.encoders.ffprobe.PictureDelay.picture_s`.
    picture_s: float = 0.0
    #: Pictures a second of the video, as the analysis just made of it says; ``None``: unknown.
    source_rate: Fraction | None = None
    #: What ffmpeg is told before the source: more of it read when one of its sounds starts late
    #: (:meth:`BdmvkitWriter._probing`), else nothing.
    probing: tuple[str, ...] = ()
    #: When a transport or program stream and its streams start, on the clock of the file: what
    #: ffmpeg counts the times of a command from. Nothing said for the other containers, nor for a
    #: title without a PGS track to copy.
    starts: FileStarts = field(default_factory=FileStarts)

    @property
    def clip_s(self) -> float:
        """What the clip lasts: its picture, after what comes before it."""
        return self.duration_s + self.tail_s


@dataclass(frozen=True, slots=True)
class _Copy:
    """A copied video that can go onto the disc."""

    chapters: tuple[float, ...]  # on its key pictures
    video_bps: int  # average rate, measured
    largest_shift: float  # largest move of a chapter (s)
    #: Of a forced copy: what the examination would have refused (the checks it skipped).
    overridden: tuple[str, ...] = ()
    #: Chapters on a key picture that is not an IDR picture (an open GOP), which no player has
    #: been tried with.
    open_gop: int = 0
    #: The clip was made a second time, the parameter sets repeated at its key pictures: for the
    #: chapters that would share a key picture without them, and/or for the first picture, which
    #: has none in front of it and cannot be made an IDR picture without.
    repeated: bool = False
    repeated_for_chapters: bool = False
    repeated_for_start: bool = False
    #: The first picture of the video was not an IDR picture and was made one.
    idr: IdrStartResult | None = None
    #: The sequence parameter set of the clip allows fields (``frame_mbs_only_flag`` 0): its
    #: pictures are coded as interlaced (PsF), whatever the analysis could read of the source.
    interlaced_coding: bool = False


@dataclass(frozen=True, slots=True)
class _Refused:
    """A copied video that cannot go onto the disc: why, and whether forcing the copy (the title's
    ``copy_unchecked``) would have taken it — nothing else stands in the way.
    """

    problems: tuple[str, ...]
    forceable: bool = False
    #: Two chapters would fall on the same key picture (among the reasons, or the only one).
    chapters: bool = False


@dataclass(frozen=True, slots=True)
class _Head:
    """What became of the first picture of a copied video (:meth:`BdmvkitWriter._start_on_idr`):
    ``scan``, the examination of the clip as it is now; ``idr``, what was done if the picture was
    made an IDR picture; ``why``, why it cannot be (in words); ``parameters``: only for want of
    parameter sets in front of it, which a second copy of the video gives; ``unprobed``: the look
    that tells whether it could be failed of itself (a copy that is not forced, which is encoded
    all the same: nothing is said of what forcing it would do).
    """

    scan: VideoScan
    idr: IdrStartResult | None = None
    why: str | None = None
    parameters: bool = False
    already_idr: bool = False
    unprobed: bool = False


def _late_picture(job: _ClipJob, delay: PictureDelay, fps: tuple[int, int]) -> _ClipJob:
    """``job`` for a picture that comes ``delay`` after the start of its clip (a television
    capture whose sound starts before its picture): the clip holds the first picture until it
    comes, so the clip is that much longer than the picture, and its chapters move with the
    picture. The encoding delays it by whole pictures of the disc (of the fit, for built
    fields, which weaves them by two); a copy starts its playlist on the first picture itself. A
    delay of less than half a picture holds nothing, but the chapters of an editor on the clock
    of the file still move onto that of the picture, or each would land on the next picture; on
    the clock of the picture, nothing changes and the job comes back.
    """
    rate = fps[0] / fps[1]
    built = job.title.fields_built
    held = delay.held(rate, built=built)
    # from the clock of the editor to that of the picture, its first one at 0
    of_picture = delay.editor_s - delay.picture_s
    if held == 0:
        if not of_picture:
            return job
        return replace(job, encode_shift_s=of_picture, copy_shift_s=of_picture)
    return replace(
        job,
        tail_s=delay.tail_s(job.duration_s, rate, built=built),
        encode_shift_s=of_picture + held / rate,
        copy_shift_s=of_picture,
    )


def _on_clip_clock(job: _ClipJob) -> _ClipJob:
    """``job`` with its chapters on the clock of its clip, copied or encoded; the chapter at 0
    stays at the start of the clip, and none comes before it.
    """
    shift = job.copy_shift_s if job.copy else job.encode_shift_s
    if not shift:
        return job

    def moved(time: float) -> float:
        # Down to the microsecond: bdmvkit writes the key frame times with six decimals, and a
        # time rounded up past that of its picture would force the key frame on the next one.
        return max(0.0, math.floor((time + shift) * 1_000_000) / 1_000_000)

    chapters = tuple(moved(time) if time > 0 else time for time in job.title.chapters)
    return replace(
        job,
        title=replace(job.title, chapters=chapters),
        editor_chapters=job.title.chapters,
    )


def _half_up(value: Fraction) -> int:
    """``value`` to the nearest whole number, a half up, as ffmpeg rounds a time that is not
    negative.
    """
    return math.floor(value + Fraction(1, 2))


def _disc_picture(job: _ClipJob, shown: Fraction, first: Fraction, fps: tuple[int, int]) -> int:
    """The number of the picture of the disc at ``fps`` that shows the picture of the source that
    shows at ``shown``, on the clock of the chapter editor; ``first``: when the first picture of
    the video shows, on the same clock (read for a late picture only). As the ``fps`` filter of the
    fit brings the pictures to its rate: each to the one nearest its time on the clock of the clip,
    after the move of a late picture (:func:`~bdstyler.bdmv.video_chain.pre_filters`). Built
    fields are fitted at twice the rate of the disc, then woven two by two: the picture of the disc
    is the one that holds the picture of the source.
    """
    rate = Fraction(fps[0], fps[1])
    fit = rate * 2 if job.title.fields_built else rate
    editor = Fraction(round(job.editor_s * 1_000_000), 1_000_000)
    clip = shown + editor
    start = 0  # the picture of the fit that the first one of the video falls on
    if job.late:  # as video_chain._start_on_picture moves it, from whole microseconds
        begun = _half_up((first + editor) * 1_000_000)
        start = _half_up(Fraction(begun) * fit / 1_000_000)
        moved = _half_up(Fraction(start) * 1_000_000 / fit)
        clip = Fraction(_half_up(clip * 1_000_000) - begun + moved, 1_000_000)
    number = _half_up(clip * fit)
    if not job.title.fields_built:
        return number
    return (number - start) // 2 + (start + 1) // 2


def _kept(
    shown: Sequence[Fraction], first: Fraction | None, source: Fraction | None, pick: int
) -> Fraction:
    """The picture, among ``shown`` (that of the editor and the ones that follow it), that the
    encoding keeps: the first of them that is one in ``pick``, counted from the first picture of the
    video (``frame_pick``); the first of all when none can be told.
    """
    if pick > 1 and first is not None and source:
        for time in shown:
            if round((time - first) * source) % pick == 0:
                return time
    return shown[0]


def _as_typed(job: _ClipJob, aligned: ChapterAlignment) -> ChapterAlignment:
    """``aligned`` with the two chapters that would share a key picture named by the times of the
    editor, which the user knows, not by those of the clip.
    """
    if aligned.merged is None or not job.editor_chapters:
        return aligned
    number = list(itertools.pairwise(job.title.chapters)).index(aligned.merged)
    return replace(aligned, merged=(job.editor_chapters[number], job.editor_chapters[number + 1]))


def _clip_command(
    encode: Any,
    formats: Any,
    ffmpeg: str,
    job: _ClipJob,
    out: Path,
    *,
    fps: tuple[int, int],
    draft: bool,
    high: bool = False,
    video_format: VideoFormat = VideoFormat.HD_1080,
    repeat_headers: bool = False,
    disc: DiscType = DiscType.BD25,
) -> list[str]:
    """ffmpeg command for a movie's clip: the one of ``bdmvkit.encode.encode_clip`` (0.8.0).

    The picture is fitted to the 1920×1080 frame (1280×720 for a 720 disc, EXPERIMENTAL: its fit
    and its x264 settings come from :mod:`bdstyler.bdmv.disc_720`, ``bdmvkit.encode`` having only
    the 1080 ones), by its display aspect when its pixels are not square
    (:func:`~bdstyler.bdmv.video_chain.square_pixels`, which bdmvkit does not have), after the
    filters that the plan asks for
    (:func:`~bdstyler.bdmv.video_chain.picture_graph`: the deinterlacer, which must come first;
    the pictures woven into fields, which come last);
    the encoded audio (AC-3 at the bit rate of its plan, else bdmvkit's; LPCM with the channels,
    the rate and the depth of its source, :func:`~bdstyler.bdmv.audio_chain.lpcm_args`) is padded
    with silence so that the video alone decides the end (``-t``: its duration), a track copied
    (AC-3, DTS) is not; the gain that the measure of an encoded track gave it
    (:attr:`_ClipTrack.gain_db`, since 1.3.0) is applied before the padding, with nothing else
    changed; a track without a source stream becomes silence; chapter starts become
    key frames; each stream gets the PID that the playlists cite. The video is encoded at the
    job's average rate if it has one (``bitrate`` of ``encode_clip``), otherwise at constant
    quality: CRF 17 rather than 19 if ``high``; its peak rate is 40 Mbit/s, less beside heavy
    or many sounds, and at most 16 Mbit/s with a buffer of 14 Mbit on a DVD (``disc``, AVCHD:
    :func:`max_video_bps`, :mod:`bdstyler.bdmv.avchd`); its x264 settings code the fields of the
    source instead of flagging whole pictures interlaced when the plan keeps them (EXPERIMENTAL,
    :func:`~bdstyler.bdmv.video_chain.coding_args`).

    A TrueHD track is copied, and its AC-3 core (``_ClipTrack.core``) is encoded from it on a PID
    of its own, after the other streams, which keep their places:
    :func:`~bdstyler.bdmv.truehd.interleave` folds it into the TrueHD once the clip is made. The
    PES of such a clip are short (a frame of sound, or a few short access units of TrueHD), so
    that the two come in turn. A core that is read from a Blu-ray stream is read with its TrueHD,
    mapped to nothing (``_ClipTrack.companion``).

    A video copied as it is (``job.copy``) is taken without a filter and copied (``-c:v copy``):
    no chapter becomes a key frame, the writing moves them onto the copy's key pictures.
    ``repeat_headers`` (a copy only): the parameter sets of the stream are written ahead of each
    of its key pictures (:data:`_REPEAT_HEADERS`), nothing else changed.
    """
    title = job.title
    hd_720 = video_format is VideoFormat.HD_720
    max_bps = max_video_bps(title, disc)
    fitted = partial(disc_720.fit_filter, formats) if hd_720 else encode.fit_filter
    if hd_720:
        width, height = formats.FRAMES[disc_720.VIDEO]
        square = square_pixels((width, height))
    else:
        square = _SQUARE_PIXELS

    def fit(rate: tuple[int, int]) -> str:
        return f"{square},{fitted(rate)}"

    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y"]
    command += [*job.probing, "-i", str(title.source)]
    graph = []
    if not job.copy:
        graph.append(picture_graph(job.video_stream, title, fps, fit, job.late))
    sound: list[str] = []
    codecs: list[str] = []
    silence: int | None = None  # number of the "silence" input, added only once
    for k, track in enumerate(job.tracks):
        if track.stream is None:
            if silence is None:
                silence = command.count("-i")
                command += _SILENCE
            sound += ["-map", f"{silence}:a:0"]
        elif track.codec == "copy":
            sound += ["-map", f"0:{track.stream}"]
        else:
            gain = "" if track.gain_db is None else f"{volume_filter(track.gain_db)},"
            graph.append(f"[0:{track.stream}]{gain}apad[a{k}]")
            sound += ["-map", f"[a{k}]"]
        codecs += _audio_args(encode, track, k)
    cores = [(k, track) for k, track in enumerate(job.tracks) if track.core is not None]
    core_maps: list[str] = []
    for number, (_, track) in enumerate(cores):
        assert track.core is not None
        channels, bit_rate = track.core
        trim = f"aresample=48000,atrim=start_sample={_AC3_PRIMING}"
        graph.append(f"[0:{track.stream}]{trim}[c{number}]")
        core_maps += ["-map", f"[c{number}]"]
        codecs += encode.audio_args("ac3", channels, len(job.tracks) + number, bitrate=bit_rate)
    subtitles: list[str] = []
    for subtitle in job.subtitles:  # produced .sup: inputs after the audio (as in bdmvkit)
        if subtitle.sup is not None:
            sup = subtitle.copy_sup if job.copy and subtitle.copy_sup else subtitle.sup
            subtitles += ["-map", f"{command.count('-i')}:s:0"]
            command += ["-i", str(sup)]
        else:
            subtitles += ["-map", f"0:{subtitle.stream}"]
    if graph:
        command += ["-filter_complex", ";".join(graph)]
    # the TrueHD of the cores that are read: an output of its own, to nothing
    read = {track.stream for track in job.tracks}
    for stream in sorted({t.companion for t in job.tracks if t.companion is not None} - read):
        command += [
            "-map", f"0:{stream}", "-c", "copy", "-t", f"{job.clip_s:.3f}", "-f", "null", "-",
        ]  # fmt: skip
    picture = ["-map", f"0:{job.video_stream}"] if job.copy else ["-map", "[v]"]
    command += [*picture, *sound, *subtitles, *core_maps]
    if job.copy:
        video = ["-c:v", "copy", *(["-bsf:v", _REPEAT_HEADERS] if repeat_headers else [])]
    else:
        keys = [time for time in title.chapters if time > 0]
        rate = None if draft else job.video_bps
        if hd_720:
            video = disc_720.video_args(formats, fps, max_bps, draft, keys, rate)
        else:
            video = encode.video_args(fps, max_bps, draft, keys, bitrate=rate)
        if high and not draft and rate is None:
            video = _with_crf(video, _HIGH_CRF)
        if disc.avchd:
            video = _with_bufsize(video, min(avchd.AVCHD_VBV_BITS, max_bps))
        video = coding_args(video, title)
    command += [*video, *codecs]
    if job.subtitles:
        command += ["-c:s", "copy"]
    command += ["-streamid", f"0:{formats.VIDEO_PID}"]
    for k in range(len(job.tracks)):
        command += ["-streamid", f"{1 + k}:{formats.AUDIO_PID + k}"]
    for k in range(len(job.subtitles)):
        command += ["-streamid", f"{1 + len(job.tracks) + k}:{formats.PG_PID + k}"]
    first = 1 + len(job.tracks) + len(job.subtitles)  # the output streams of the cores
    for number, (k, _) in enumerate(cores):
        command += ["-streamid", f"{first + number}:{CORE_PID + k}"]
    if cores:
        # a PES for each AC-3 frame and for each access unit of TrueHD, those of less than 170
        # bytes grouped up to it (ffmpeg rounds 0 up to that), so that the two come in turn
        command += ["-pes_payload_size", "0"]
    command += [
        *SERVICE_NAME,  # not the title of the source, which can be too long
        "-t", f"{job.clip_s:.3f}", "-f", "mpegts", "-mpegts_m2ts_mode", "1",
        "-mpegts_pmt_start_pid", str(formats.PMT_PID), str(out),
    ]  # fmt: skip
    return command


def _extraction_zero_s(
    starts: FileStarts, read: Sequence[int], extracted: Mapping[int, Path]
) -> float | None:
    """The time of the file that the command that wrote the ``.sup`` files ``extracted`` (stream →
    file), and that read the streams ``read``, counts as 0. ``None``: not said.

    ffmpeg does not agree with itself here: up to 7.1 it counts from the earliest of the streams
    that a command reads even before the start of the file (a subtitle track that starts a second
    or more before the picture and the sounds), later versions never before it. The ``.sup`` of
    the earliest track says which: counted from it, its first packet is written at 0. Anything
    else there says nothing: a track that the analysis did not reach (it starts with the file), or
    a packet that ffmpeg moved by a jump of the clock (files put end to end).
    """
    zero = starts.zero_s(read)
    found = [starts.streams[index] for index in read if index in starts.streams]
    if zero is None or not found or min(found) > zero - 0.001:
        return zero
    earliest = min(found)
    for stream, sup in extracted.items():
        if starts.streams.get(stream) == earliest:
            first = first_time(sup)
            if first is not None and abs(first) <= 90:  # 1 ms
                return earliest
    return zero


def _long_before(starts: FileStarts, read: Sequence[int], zero_s: float | None) -> bool:
    """Does ``zero_s``, what a command counts as 0, come long before the pictures and the sounds
    that it reads, ``read`` (:data:`_CLOCK_JUMP_S`)? A sound that it does not read does not count:
    ffmpeg measures its jump from the packets that it reads.
    """
    first = starts.zero_s(read)
    if zero_s is None or first is None:
        return False
    return zero_s < first - _CLOCK_JUMP_S


def _extraction_lead_ms(starts: FileStarts, clip: Sequence[int], zero_s: float | None) -> int:
    """By how much (ms) the clock of the extraction, which counts from ``zero_s`` of the file
    (:func:`_extraction_zero_s`), starts after that of the clip, which takes the streams
    ``clip``: what its times are moved by to fall on the clip's. Below 0 when ffmpeg counted from
    a subtitle track that starts before the picture and the sounds, above 0 when the subtitles
    are read alone. 0 when either is not said (:attr:`_ClipJob.starts`).
    """
    of_clip = starts.zero_s(clip)
    if of_clip is None or zero_s is None:
        return 0
    return round((zero_s - of_clip) * 1000)


def _with_crf(video: list[str], crf: str) -> list[str]:
    """Options of ``encode.video_args`` at another constant quality, nothing else changed."""
    index = video.index("-crf")  # always there without an average rate (bdmvkit 0.8.0, tested)
    return [*video[: index + 1], crf, *video[index + 2 :]]


def _with_bufsize(video: list[str], bits: int) -> list[str]:
    """Options of ``encode.video_args`` with another buffer, nothing else changed."""
    index = video.index("-bufsize")  # always there (bdmvkit 0.8.0, tested)
    return [*video[: index + 1], str(bits), *video[index + 2 :]]


def _audio_args(encode: Any, track: _ClipTrack, k: int) -> list[str]:
    """ffmpeg options of the output audio stream ``k``: ``bdmvkit``'s for AC-3 and a copy, ours
    for LPCM (``bdmvkit``'s are 16-bit stereo at 48 kHz, whatever the source is).
    """
    if track.codec == "lpcm":
        return lpcm_args(k, track.bit_depth, track.sample_rate)
    args: list[str] = encode.audio_args(track.codec, track.channels, k, bitrate=track.bit_rate)
    return args


def _clip_track(
    title: TitlePlan,
    audio: AudioPlan,
    audio_streams: Sequence[int],
    companions: Mapping[int, int] | None = None,
) -> _ClipTrack:
    """Clip track for ``audio``; ``audio_streams``: indexes of the file's audio streams;
    ``companions``: the TrueHD stream of each of its AC-3 cores of a Blu-ray stream.

    Without a designated stream, it is the file's first audio stream — or silence if it has none.
    """
    stream = audio.stream_index
    if stream is None:
        stream = audio_streams[0] if audio_streams else None
    elif stream not in audio_streams:
        raise BackendError(
            tr(
                "« {title} » : le flux {stream} n'est pas une piste audio de {file}. "
                "Analysez à nouveau le titre."
            ).format(title=title.name, stream=stream, file=title.source.name)
        )
    codec = "copy" if audio.copy else audio.codec
    if stream is None and codec == "copy":
        raise BackendError(
            tr("« {title} » : aucune piste audio à copier dans {file}").format(
                title=title.name, file=title.source.name
            )
        )
    core = None
    if audio.codec == "truehd":
        core = (core_channels(audio.channels), core_bps(audio.channels, audio.bit_rate))
    return _ClipTrack(
        stream=stream,
        codec=codec,
        channels=audio.channels,
        bit_rate=None if core else audio.bit_rate,  # a TrueHD: its core has its own
        sample_rate=audio.sample_rate,
        bit_depth=audio.bit_depth,
        core=core,
        companion=None if stream is None or companions is None else companions.get(stream),
    )


def _other_bps(title: TitlePlan) -> int:
    """Rate of what goes with a movie's picture: its sound, and room for its subtitles."""
    return sum(audio_bps(audio) for audio in title.audio) + _SUBTITLE_BPS * len(title.subtitles)


def _max_ts_bps(disc: DiscType) -> int:
    """The most that the transport stream of a disc of ``disc`` carries, in bit/s."""
    return avchd.AVCHD_TS_BPS if disc.avchd else _MAX_TS_BPS


def _max_peak_bps(disc: DiscType) -> int:
    """The highest rate that a picture of a disc of ``disc`` may have, in bit/s."""
    return avchd.AVCHD_VIDEO_BPS if disc.avchd else _MAX_VIDEO_BPS


def max_video_bps(title: TitlePlan, disc: DiscType = DiscType.BD25) -> int:
    """The highest rate that the picture of a movie may have: 40 Mbit/s, and no more than what its
    sound and subtitles leave of the transport stream (as :func:`_fit_rates` bounds it) when it
    keeps a sound that is not AC-3 — LPCM or DTS, which can take tens of Mbit/s. With AC-3 alone,
    it is 40 Mbit/s as it always was, unless the sounds take more than
    :data:`_AC3_BESIDE_40_BPS` together (many of them: a title holds up to 32), and then what
    they leave of the stream, the subtitles apart.
    On a DVD (``disc``, AVCHD): 16 Mbit/s, and always no more than what its 18 Mbit/s leave.
    """
    if not disc.avchd and all(audio.codec == "ac3" for audio in title.audio):
        sound = sum(audio_bps(audio) for audio in title.audio)
        if sound <= _AC3_BESIDE_40_BPS:
            return _MAX_VIDEO_BPS
        return int(_MAX_TS_BPS / _MUX_OVERHEAD) - sound
    return min(_max_peak_bps(disc), int(_max_ts_bps(disc) / _MUX_OVERHEAD) - _other_bps(title))


def _over_dvd_rate(scan: VideoScan, peak: int, duration_s: float) -> bool:
    """Whether the stream of ``scan`` is above what a DVD takes: it announces a peak above
    ``peak`` (that of this title), or its average is above the AVCHD peak. A forced copy would write
    it all the same, on a disc that a player would hardly read: the hint does not suggest it.
    """
    sps = scan.sps
    announced = max(sps.nal_hrd.bit_rates) if sps is not None and sps.nal_hrd is not None else 0
    return announced > peak or scan.video_bytes * 8 > avchd.AVCHD_VIDEO_BPS * duration_s


def _plays(length_s: float, at_least_s: float) -> int:
    """How many plays in a row of ``length_s`` seconds it takes to last ``at_least_s``."""
    return 1 if length_s <= 0 else max(1, math.ceil(at_least_s / length_s))


def music_plays(length_s: float) -> int:
    """How many times in a row the clip of a menu plays a music of ``length_s`` seconds: enough
    to last :data:`MUSIC_AT_LEAST_S`.
    """
    return _plays(length_s, MUSIC_AT_LEAST_S)


def clip_seconds(
    *,
    music: bool,
    music_s: float | None = None,
    chosen_s: float | None = None,
    video_s: float | None = None,
) -> float | None:
    """How long the clip of a menu lasts (s); ``None`` for a still menu, whose clip is one second
    of picture, and while the length of its music is not known.

    ``chosen_s``, the length chosen for a menu that moves, when it has one. Else long enough that
    the player seldom starts the menu again: at least :data:`MUSIC_AT_LEAST_S`, and with a video
    (``video_s``, its length) at least as long as it, up to :data:`VIDEO_AT_MOST_S`. A music
    is played whole, as many times as it takes, the video looping under it and cut at its end; a
    video alone is played whole too, unless it is longer than :data:`VIDEO_AT_MOST_S`.

    ``music``: the menu has a music, of ``music_s`` seconds (``None``: not analyzed). ``video_s``:
    ``None`` without a video background; for one whose length is not known, give
    :data:`VIDEO_AT_MOST_S` (an estimate then counts the most that it may take).
    """
    if not music and video_s is None:
        return None
    if chosen_s is not None:
        return chosen_s
    at_least = MUSIC_AT_LEAST_S
    if video_s is not None:
        if video_s <= 0:  # not a length: counted as long as it may be
            video_s = VIDEO_AT_MOST_S
        at_least = max(at_least, min(video_s, VIDEO_AT_MOST_S))
    if music:
        return None if music_s is None else music_s * _plays(music_s, at_least)
    assert video_s is not None
    if video_s > VIDEO_AT_MOST_S:
        return VIDEO_AT_MOST_S
    return video_s * _plays(video_s, at_least)


def _clip_length(menu: MenuPlan) -> float | None:
    """:func:`clip_seconds` of ``menu``."""
    video_s = None
    if menu.video is not None:
        video_s = VIDEO_AT_MOST_S if menu.video_s is None else menu.video_s
    return clip_seconds(
        music=menu.music is not None, music_s=menu.music_s, chosen_s=menu.length_s, video_s=video_s
    )


def video_menu_estimate(menu: Menu, *, avchd: bool) -> tuple[float, int] | None:
    """How long the clip of ``menu`` lasts (s) and the room that it may take (bytes), from the
    model alone, for a menu with a video behind it; ``None``: it has none, or the length of its
    music is not known. ``avchd``: the disc is an AVCHD one. A video not analyzed counts as long
    as a video alone may make its menu.
    """
    background = menu.background
    if background.video is None:
        return None
    length = background.video_duration_ms
    music = menu.music
    music_s = None
    if music is not None and music.duration_ms is not None:
        music_s = music.duration_ms / 1000
    seconds = clip_seconds(
        music=music is not None,
        music_s=music_s,
        chosen_s=None if menu.clip_duration_ms is None else menu.clip_duration_ms / 1000,
        video_s=VIDEO_AT_MOST_S if length is None else length / 1000,
    )
    if seconds is None:
        return None
    peak = AVCHD_MENU_VIDEO_BPS if avchd else MENU_VIDEO_BPS
    return seconds, _video_room(peak, seconds, music=music is not None)


def _fades(menu: MenuPlan, total_s: float) -> list[str]:
    """The filters of the fades of the music of ``menu``, once for a clip of ``total_s`` seconds: a
    fade-in at its start, a fade-out that ends with it, each only when it has a length
    (``afade`` given ``d=0`` fades for about a second). In whole milliseconds, so that no length
    too small to write is left.
    """
    total = round(total_s * 1000)
    fade_in = min(round(menu.fade_in_s * 1000), total)
    fade_out = min(round(menu.fade_out_s * 1000), total - fade_in)
    filters = []
    if fade_in > 0:
        filters.append(f"afade=t=in:st=0:d={fade_in / 1000:.3f}")
    if fade_out > 0:
        start = (total - fade_out) / 1000
        filters.append(f"afade=t=out:st={start:.3f}:d={fade_out / 1000:.3f}")
    return filters


def _music_not_repeated(menu: MenuPlan, error: Exception) -> BackendError:
    assert menu.music is not None
    return BackendError(
        tr("Menu « {menu} » : la musique {file} n'a pas pu être répétée ({error}).").format(
            menu=menu.name, file=menu.music.name, error=error
        )
    )


def _fold_cost(job: _ClipJob) -> float:
    """What folding the cores into the TrueHD of the clip of ``job`` costs the progress, in seconds
    of picture encoded; 0 when it keeps no TrueHD.
    """
    if all(track.core is None for track in job.tracks):
        return 0.0
    return _FOLD_COST * job.duration_s


def _encode_cost(jobs: Sequence[_ClipJob]) -> float:
    """What making the clips costs the progress, in seconds of picture encoded: a copy of the
    video counts :data:`_COPY_COST` of an encoding of the same length; folding the core of a
    TrueHD comes on top (:func:`_fold_cost`).
    """
    return sum(job.duration_s * (_COPY_COST if job.copy else 1.0) + _fold_cost(job) for job in jobs)


class _ClipsBar:
    """The part of the progress bar that the clips of the movies take, and where it ends.

    The clips share what lies between ``lead`` (what the measure of the loudness has taken) and
    :data:`_ENCODE_SHARE`, in proportion to what each costs (:func:`_encode_cost`); the writing of
    the folder and the correction of the ATS have the rest. That plan holds as long as every copy
    is taken. A copy that is refused once its clip is examined brings the encoding of its title,
    which costs ten times what the copy did and was not in the plan: when every movie of the disc
    was to be copied, the copies had taken the whole share, and the bar stood at 80 % for as long
    as x264 worked (hours, on a slow computer), the time left growing. A copy made a second time
    (the parameter sets repeated at its key pictures) brings a copy more. :meth:`replan` plans
    again what is left of the bar, from where the bar is (it never goes back), between the work
    that is left and what comes after the clips, which keeps the cost it had: the bar goes on,
    more slowly, through the encoding, and the clips end later (:attr:`end`).
    """

    def __init__(self, lead: float, cost: float) -> None:
        self.position = lead  # where the bar is
        self.end = _ENCODE_SHARE  # where the clips end
        self._scale = _ENCODE_SHARE - lead  # what the clips still to make share of the bar…
        self._cost = cost  # …in proportion to what they cost
        # What comes after the clips, in that cost: the bar it has is worth as much as the clips'.
        # A disc of no clip has nothing to plan again.
        self._after = (1.0 - _ENCODE_SHARE) * cost / self._scale if self._scale > 0 else 0.0

    def copied(self, seconds: float) -> float:
        """Moves the bar over the copy of ``seconds`` of picture, and returns where it is."""
        return self.spend(_COPY_COST * seconds)

    def spend(self, cost: float) -> float:
        """Moves the bar over work that costs ``cost`` (:func:`_encode_cost`), and returns where
        it is.
        """
        self.position += self._scale * cost / self._cost
        return self.position

    def replan(self, work: float) -> None:
        """Plans the bar again once the clips have more to make than it held: a copy is refused,
        or made a second time. ``work``: what the clips still to make cost now
        (:func:`_encode_cost`): the copies to come, and every title to encode, the one whose copy
        was just refused included — or the copy that is made again, as one more.
        """
        scale = (1.0 - self.position) * work / (work + self._after)
        self._scale, self._cost = scale, work
        self.end = self.position + scale


def _after_the_clips(context: TaskContext, end: float) -> TaskContext:
    """``context`` for what comes after the clips, the writing of the folder and the correction of
    the ATS, which are written as if the clips ended at :data:`_ENCODE_SHARE`: when they end at
    ``end``, later (:class:`_ClipsBar`), those phases are brought into what is left of the bar, in
    the same proportions.
    """
    parent = context.progress
    if parent is None or end == _ENCODE_SHARE:
        return context

    def mapped(message: str, fraction: float) -> None:
        after = (fraction - _ENCODE_SHARE) / (1.0 - _ENCODE_SHARE)
        parent(message, min(1.0, end + (1.0 - end) * after))

    return TaskContext(progress=mapped, cancel=context.cancel)


def _plan_second_pass(
    bar: _ClipsBar, work: Sequence[_ClipJob], seconds: float, encoded: bool = False
) -> tuple[float, float]:
    """Plans the bar again for a copy that is made a second time, and gives the part of the bar
    that the second pass takes: from where the bar is. ``work``: the clips still to make, that
    copy included once more (the copies to come, every title to encode); ``seconds``: its length;
    ``encoded``: the title is encoded after it all the same, because the checks refuse its copy
    whatever the second pass does to it: that encoding, which costs ``seconds``, is part of the
    work (planned for later, it would have only what the second pass left of the bar: for the one
    movie of a disc, a fifth of the part of the bar that the copy had left).
    """
    bar.replan(_encode_cost(work) + (seconds if encoded else 0.0))
    start = bar.position
    return start, bar.copied(seconds)


def _plan_idr_start(
    bar: _ClipsBar, work: Sequence[_ClipJob], seconds: float, later: float = 0.0
) -> tuple[float, float]:
    """Plans the bar again for the first picture of a copy made an IDR picture, a work that the
    plan of the bar did not hold, and gives the part of the bar that it takes: from where the bar
    is. ``work``: the clips still to make once this copy is; ``seconds``: its length; ``later``:
    what this copy still costs after that (:func:`_fold_cost`).
    """
    cost = _IDR_COST * seconds
    bar.replan(_encode_cost(work) + cost + later)
    start = bar.position
    return start, bar.spend(cost)


def _menu_bytes(menu: MenuPlan) -> int:
    """Room allowed for the clip of a menu: with music, its picture and its sound (AC-3 stereo)
    for as long as the clip lasts (:func:`clip_seconds`) — a length still unknown counts for
    nothing: see :func:`_durations`; with a video behind it, its video at the peak rate of the
    menus, and the sound of a music only.
    """
    seconds = _clip_length(menu)
    if seconds is None:
        return _MENU_BYTES
    if menu.video is not None:
        return _video_room(menu.video_max_bps, seconds, music=menu.music is not None)
    bits = (_MENU_PICTURE_BPS + AC3_STEREO_BPS) * seconds
    return _MENU_BYTES + math.ceil(bits / 8 * _MUX_OVERHEAD)


def _video_room(video_bps: int, seconds: float, *, music: bool) -> int:
    """:func:`_menu_bytes` of a clip of ``seconds`` with a video behind its menu."""
    bits = (video_bps + (AC3_STEREO_BPS if music else 0)) * seconds
    return _MENU_BYTES + math.ceil(bits / 8 * _MUX_OVERHEAD)


def menu_room(menu: MenuPlan) -> int:
    """The most room that the clip of ``menu`` may take (bytes), as ``size_bound`` counts it."""
    return _menu_bytes(menu)


def _fixed_bytes(plan: DiscPlan) -> int:
    """Room that no rate decides: the files of the disc, the menus, and for each movie its files
    and the slack of the video buffer (as ``size_bound`` counts them, rounding included).
    """
    movie = _TITLE_FILES_BYTES + math.ceil(_VBV_BITS / 8 * _MUX_OVERHEAD) + 1
    menus = sum(_menu_bytes(menu) for menu in plan.menus) + clip_bytes(plan)
    return _DISC_FILES_BYTES + menus + movie * len(plan.titles)


def _video_bound(title: TitlePlan, disc: DiscType, fitted: int | None) -> int:
    """The video rate that ``size_bound`` counts for a movie: ``fitted``, that of the video fitted
    to the disc, else the peak rate (a forced copy keeps that of its source, when it is more).
    """
    if fitted is not None:
        return fitted
    video = max_video_bps(title, disc)
    if title.copy_unchecked:
        video = max(video, title.copy_bps or 0)
    return video


def _movie_bytes(title: TitlePlan, video_bps: int, duration_s: float) -> int:
    """The most room that the clip of a movie of ``duration_s`` takes, as ``size_bound`` counts
    it, with a picture of ``video_bps``.
    """
    bits = (video_bps + _other_bps(title)) * duration_s + _VBV_BITS
    return math.ceil(bits / 8 * _MUX_OVERHEAD)


def _keeps_truehd(title: TitlePlan) -> bool:
    return any(audio.codec == "truehd" for audio in title.audio)


def fold_room(plan: DiscPlan) -> int:
    """Room that a disc takes beside itself while it is written, to fold the AC-3 core of a
    TrueHD into it (:func:`~bdstyler.bdmv.truehd.interleave`): the clip of the movie is written a
    second time, then takes the place of the first. That of the largest movie that keeps a
    TrueHD, as ``size_bound`` counts it; 0 without one, or while a length is unknown.
    """
    if not any(_keeps_truehd(title) for title in plan.titles):
        return 0
    durations = _durations(plan)
    if durations is None:
        return 0
    rates = None
    if plan.video_quality is VideoQuality.FIT:
        rates = _fit_rates(plan, durations, _copy_rates(plan))
    return max(
        _movie_bytes(
            title,
            _video_bound(title, plan.disc_type, None if rates is None else rates[number]),
            durations[number],
        )
        for number, title in enumerate(plan.titles)
        if _keeps_truehd(title)
    )


def _durations(plan: DiscPlan) -> list[float] | None:
    """Length of each movie from the analysis; ``None`` while one is unknown, or the length of
    the clip of a menu with music (that of its music, unless one is chosen): nothing can be
    counted yet.
    """
    if any(menu.music is not None and _clip_length(menu) is None for menu in plan.menus):
        return None
    found: list[float] = []
    for title in plan.titles:
        if title.duration_s is None:
            return None
        found.append(title.duration_s)
    return found


def _fit_rates(
    plan: DiscPlan, durations: Sequence[float], copies: Sequence[int | None] | None = None
) -> tuple[int, ...] | None:
    """Average video rate of each movie that fills the disc, shared as ``bdmvkit.plan.plan_disc``
    shares it: what the sound, the subtitles, the menus and the files leave of the disc (less
    its reserve), shared by time; each movie at most at the peak rate, and at what its transport
    stream leaves beside its sound. ``copies``: the rate of each movie whose video is copied —
    it is not fitted, it takes its room first —, ``None`` for the others. ``None``: nothing is
    left for the picture of the movies to encode.
    """
    fixed: list[int | None] = list(copies) if copies is not None else [None] * len(durations)
    others = [_other_bps(title) for title in plan.titles]
    usable = int(_DISC_BYTES[plan.disc_type] * (1 - _RESERVE)) - _fixed_bytes(plan)
    sound = sum(other * seconds for other, seconds in zip(others, durations, strict=True))
    copied = sum(
        rate * seconds for rate, seconds in zip(fixed, durations, strict=True) if rate is not None
    )
    total = sum(seconds for rate, seconds in zip(fixed, durations, strict=True) if rate is None)
    share = (usable * 8 / _MUX_OVERHEAD - sound - copied) / total if total > 0 else 0.0
    peak = _max_ts_bps(plan.disc_type) / _MUX_OVERHEAD
    rates = tuple(
        int(min(share, _max_peak_bps(plan.disc_type), peak - other)) if rate is None else rate
        for rate, other in zip(fixed, others, strict=True)
    )
    fitted = [rate for rate, own in zip(rates, fixed, strict=True) if own is None]
    return rates if rates and (not fitted or min(fitted) >= 1) else None


def _copy_rates(plan: DiscPlan) -> list[int | None]:
    """Video rate of each movie whose video is copied, before the copy measures it: the
    analysis's, else the peak rate; ``None`` for the others. On a DVD, at most the peak that
    its title may carry, which the examination holds a copy to, unless it is forced.
    """
    rates: list[int | None] = []
    for title in plan.titles:
        rate = None
        if title.copy_video:
            rate = title.copy_bps or _max_peak_bps(plan.disc_type)
            if plan.disc_type.avchd and not title.copy_unchecked:
                rate = min(rate, max_video_bps(title, plan.disc_type))
        rates.append(rate)
    return rates


def _no_room(plan: DiscPlan) -> str:
    if any(title.copy_video for title in plan.titles):
        return tr(
            "le son, les sous-titres, les menus et les vidéos copiées remplissent déjà un "
            "{disc} : il ne reste rien pour la vidéo ajustée au disque"
        ).format(disc=plan.disc_type.label)
    return tr(
        "le son, les sous-titres et les menus remplissent déjà un {disc} : il ne reste rien "
        "pour la vidéo ajustée au disque"
    ).format(disc=plan.disc_type.label)


def _check_chapters(title: TitlePlan, duration_s: float) -> None:
    """Every chapter must start before the end of the picture, measured just now.

    The project's analysis may be out of date (file replaced since), or it gave the length of the
    file while the picture ends before the sound. bdmvkit would then move the chapter onto the
    last key frame, or drop it, and the menus would jump to the wrong scene.
    """
    late = [time for time in title.chapters if time >= duration_s]
    if late:
        raise BackendError(
            tr(
                "« {title} » : le chapitre à {time} est au-delà de la fin de la vidéo de {file} "
                "({duration}). Analysez à nouveau le titre, puis corrigez ses chapitres."
            ).format(
                title=title.name,
                time=_timecode(late[0]),
                file=title.source.name,
                duration=_timecode(duration_s),
            )
        )


def _check_sound(
    title: TitlePlan, info: MediaInfo, avchd: bool = False, late: bool = False
) -> None:
    """Every sound that the plan keeps (a DTS copied, an LPCM track) must still be what the plan
    made it, as the file reads now. ``late``: a sound of the file starts late, so an AC-3 that is
    copied is checked too: an analysis that read less of the file may have taken it for stereo.

    The analysis of the project may be out of date (file replaced since): a DTS track declared
    wrongly would only be refused when the disc is written, after hours of encoding, and an LPCM
    track would be written with the wrong channels or depth without any error at all.
    """
    streams = {stream.index: stream for stream in info.audio}
    for number, audio in enumerate(title.audio, 1):
        if audio.codec == "ac3" and not (late and audio.copy):
            continue
        index = audio.stream_index
        if index is None and info.audio:
            index = info.audio[0].index
        stream = streams.get(index) if index is not None else None
        reason = changed_sound(audio, stream, avchd)
        if reason is not None:
            raise BackendError(
                tr(
                    "« {title} » : la piste audio {number} de {file} ne peut plus être gardée "
                    "telle quelle ({reason}). Analysez à nouveau le titre."
                ).format(title=title.name, number=number, file=title.source.name, reason=reason)
            )


def _timecode(seconds: float) -> str:
    """``HH:MM:SS.mmm``, as the chapter list shows times."""
    minutes, millis = divmod(round(seconds * 1000), 60_000)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{millis // 1000:02d}.{millis % 1000:03d}"


def _idr_note(name: str, done: IdrStartResult) -> str:
    """What the user must know of a video whose first picture was made an IDR picture: how many
    pictures were left out (those that lead it on the screen), how far the numbers of the pictures
    were made again, and that no player has been tried with it.
    """
    if done.until is None:
        scope = tr("sur toute la vidéo, qui n'a pas d'autre image IDR")
    else:
        scope = tr("jusqu'à la prochaine image IDR, à {seconds:.1f} s").format(seconds=done.until)
    dropped = trn("{count} image retirée", "{count} images retirées", done.dropped).format(
        count=done.dropped
    )
    return tr(
        "« {name} » : la vidéo commençait par une image I qui n'est pas une image IDR ; elle en "
        "est devenue une, sans ré-encodage ({dropped}, numéros des images refaits {scope}) ; pas "
        "essayé sur une platine."
    ).format(name=name, dropped=dropped, scope=scope)


def _repeated_note(name: str, copy: _Copy) -> str:
    """What the user must know of a video that was copied a second time with the parameter sets
    repeated at its key pictures, and why it was: for its chapters, for its first picture, or both.
    """
    if copy.repeated_for_chapters and copy.repeated_for_start:
        return tr(
            "« {name} » : la vidéo a été copiée une seconde fois, avec les jeux de paramètres "
            "(SPS, PPS) répétés à ses images clés, pour que ses chapitres aient chacun la leur "
            "et que sa première image puisse devenir une image IDR ; pas essayé sur une platine."
        ).format(name=name)
    if copy.repeated_for_start:
        return tr(
            "« {name} » : la vidéo a été copiée une seconde fois, avec les jeux de paramètres "
            "(SPS, PPS) répétés à ses images clés, pour que sa première image puisse devenir une "
            "image IDR ; pas essayé sur une platine."
        ).format(name=name)
    return tr(
        "« {name} » : la vidéo a été copiée une seconde fois, avec les jeux de paramètres (SPS, "
        "PPS) répétés à ses images clés, pour que ses chapitres aient chacun la leur ; pas essayé "
        "sur une platine."
    ).format(name=name)


def _merged_problems(aligned: ChapterAlignment, scan: VideoScan, why_not: str | None) -> list[str]:
    """Why two chapters would fall on the same key picture, in words — none if they do not: the
    video has so few places where a chapter can go (how many, how far apart), or I pictures that
    are not IDR pictures and cannot be one (no recovery point SEI message; no parameter sets).
    ``why_not``: why the sets could not be repeated at the pictures that lack them, if that was
    tried (:meth:`BdmvkitWriter._repeat_parameter_sets`).
    """
    if aligned.merged is None:
        return []
    first, second = aligned.merged
    problems = [
        tr("les chapitres à {first} et à {second} tomberaient sur la même image clé").format(
            first=_timecode(first), second=_timecode(second)
        )
    ]
    if len(scan.chapter_entries) == 1:
        problems.append(tr("la vidéo n'a qu'une image clé où un chapitre puisse aller"))
    elif aligned.key_gap is not None:
        problems.append(
            tr(
                "la vidéo a {count} images clés où un chapitre puisse aller, avec au plus "
                "{seconds:.3f} s d'écart entre deux voisines"
            ).format(count=len(scan.chapter_entries), seconds=aligned.key_gap)
        )
    if scan.entries_without_recovery:
        problems.append(
            trn(
                "{count} image I qui n'est pas une image IDR n'a pas de message SEI de point de "
                "reprise : un chapitre ne peut pas y aller",
                "{count} images I qui ne sont pas des images IDR n'ont pas de message SEI de "
                "point de reprise : un chapitre ne peut pas y aller",
                scan.entries_without_recovery,
            ).format(count=scan.entries_without_recovery)
        )
    if scan.entries_without_parameters:
        problems.append(
            trn(
                "{count} image I qui n'est pas une image IDR n'a pas de jeux de paramètres (SPS, "
                "PPS) : un chapitre ne peut pas y aller",
                "{count} images I qui ne sont pas des images IDR n'ont pas de jeux de paramètres "
                "(SPS, PPS) : un chapitre ne peut pas y aller",
                scan.entries_without_parameters,
            ).format(count=scan.entries_without_parameters)
        )
        if why_not is not None:
            problems.append(
                tr("ces jeux de paramètres n'ont pas pu y être répétés : {reason}").format(
                    reason=why_not
                )
            )
    return problems


def _clip_subtitle(
    title: TitlePlan, subtitle: SubtitlePlan, info: MediaInfo, assets_dir: Path
) -> _ClipSubtitle:
    """Subtitle track of the clip; a PGS stream of the source must still be present."""
    if subtitle.asset is not None:
        return _ClipSubtitle(sup=(assets_dir / subtitle.asset).resolve())
    pgs = {s.index for s in info.subtitles if s.codec == "hdmv_pgs_subtitle"}
    if subtitle.stream_index not in pgs:
        raise BackendError(
            tr(
                "« {title} » : le flux {stream} n'est pas une piste de sous-titres PGS de {file}"
            ).format(title=title.name, stream=subtitle.stream_index, file=title.source.name)
        )
    return _ClipSubtitle(stream=subtitle.stream_index, offset_ms=subtitle.offset_ms)


def _fitted(
    plan: DiscPlan, jobs: Sequence[_ClipJob], copies: Sequence[int | None] | None = None
) -> list[_ClipJob]:
    """The jobs at the average rates that fill the disc, from the lengths just measured;
    ``copies``: the rate of each copied video (:func:`_fit_rates`), by default as the plan
    estimates it.
    """
    fixed = _copy_rates(plan) if copies is None else copies
    rates = _fit_rates(plan, [job.clip_s for job in jobs], fixed)
    if rates is None:
        raise UnsupportedPlanError([_no_room(plan)])
    return [
        job if job.copy else replace(job, video_bps=rate)
        for job, rate in zip(jobs, rates, strict=True)
    ]


def _import_kit() -> tuple[Any, Any, Any]:
    """``bdmvkit``, ``bdmvkit.encode`` and ``bdmvkit.formats``, imported on demand. The programs
    that ``bdmvkit`` starts show no console window (:mod:`bdstyler.bdmv.kit_consoles`).
    """
    try:
        kit = importlib.import_module("bdmvkit")
        encode = importlib.import_module("bdmvkit.encode")
        formats = importlib.import_module("bdmvkit.formats")
    except ImportError as exc:
        raise BackendUnavailableError(
            tr(
                "La bibliothèque « bdmvkit » n'est pas installée "
                '(pip install "bdstyler[bdmvkit]").'
            )
        ) from exc
    hide_consoles(encode)
    return kit, encode, formats


class BdmvkitWriter:
    """Writes a BDMV folder with ``bdmvkit`` (see the module for the steps)."""

    name = "bdmvkit"

    # ------------------------------------------------------------------ contract
    def missing_requirements(self) -> list[str]:
        missing: list[str] = []
        try:
            importlib.import_module("bdmvkit")
        except ImportError:
            missing.append(
                tr('la bibliothèque Python « bdmvkit » (pip install "bdstyler[bdmvkit]")')
            )
        missing.extend(
            tr("« {tool} » ({hint})").format(tool=tool, hint=tr(TOOL_HINT))
            for tool in ("ffmpeg", "ffprobe")
            if shutil.which(tool) is None
        )
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is not None and lacks_libx264(ffmpeg):
            # an LGPL build, for example: the encoding of the films and of the menus would stop
            # on an option that it does not know, without saying why
            missing.append(
                tr(
                    "un ffmpeg avec l'encodeur libx264 (« {path} » est construit sans lui : "
                    "installez une version qui le contient, puis indiquez son dossier dans les "
                    "Préférences)"
                ).format(path=ffmpeg)
            )
        return missing

    def unsupported(self, plan: DiscPlan) -> list[str]:
        problems: list[str] = []
        if not plan.titles:
            problems.append(tr("au moins un titre est nécessaire"))
        if plan.video_format is VideoFormat.HD_720:
            problems += disc_720.unsupported(plan)
        else:
            rate = (plan.frame_rate.numerator, plan.frame_rate.denominator)
            if rate not in _SUPPORTED_RATES:
                problems.append(
                    tr(
                        "cadence de {label} i/s non prise en charge (23.976, 25 ou 29.97 seulement)"
                    ).format(label=plan.frame_rate.label)
                )
            problems.extend(
                tr("menu « {name} » en {width}×{height} : seul 1920×1080 est géré").format(
                    name=menu.name, width=menu.width, height=menu.height
                )
                for menu in plan.menus
                if (menu.width, menu.height) != _MENU_SIZE
            )
        problems.extend(
            tr("{popup} : {width}×{height}, alors que les images du disque sont en {frame}").format(
                popup=title.popup.name,
                width=title.popup.width,
                height=title.popup.height,
                frame="{}×{}".format(*plan.frame_size),
            )
            for title in plan.titles
            if title.popup is not None
            and (title.popup.width, title.popup.height) != plan.frame_size
        )
        problems.extend(
            tr(
                "« {name} » : une vidéo à {rate} i/s n'est écrite que par une copie forcée, sur "
                "un disque 1080"
            ).format(name=title.name, rate=plan.rate_of(title).label)
            for title in plan.titles
            if (title.video_rate is not None or title.declared_progressive)
            and not _own_rate_allowed(plan, title)
        )
        problems.extend(
            tr(
                "« {name} » : le son gardé laisse moins de {rate:g} Mbit/s à l'image (le flux "
                "d'un disque en porte {total:g})"
            ).format(
                name=title.name,
                rate=_MIN_VIDEO_PEAK_BPS / 1_000_000,
                total=_max_ts_bps(plan.disc_type) / 1_000_000,
            )
            for title in plan.titles
            if max_video_bps(title, plan.disc_type) < _MIN_VIDEO_PEAK_BPS
        )
        if plan.video_quality is VideoQuality.FIT and plan.titles:
            durations = _durations(plan)
            if durations is not None and _fit_rates(plan, durations, _copy_rates(plan)) is None:
                problems.append(_no_room(plan))
        return problems

    def size_bound(self, plan: DiscPlan) -> int | None:
        """Every movie at the peak video rate (the encoding at constant quality stays below it,
        a copy too: its examination holds it to it — a forced copy, which nothing holds, at its
        own average rate when that is more), or at its average rate when the video is fitted to
        the disc (the reserve of the disc takes the encoder missing it; a copy at its own), its
        sound at the rate of its codec, plus room for the menus (with music: for as long as their
        clips last) and the navigation files.
        """
        if _durations(plan) is None:
            return None
        rates = self.video_rates(plan)
        total = _DISC_FILES_BYTES + sum(_menu_bytes(menu) for menu in plan.menus)
        total += clip_bytes(plan)
        for number, title in enumerate(plan.titles):
            if title.duration_s is None:
                return None
            video = _video_bound(title, plan.disc_type, None if rates is None else rates[number])
            total += _movie_bytes(title, video, title.duration_s) + _TITLE_FILES_BYTES
        return total

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        """For "fit to disc", from the lengths of the analysis; the writing computes the rates
        again from the lengths it measures.
        """
        if plan.video_quality is not VideoQuality.FIT:
            return None
        durations = _durations(plan)
        return None if durations is None else _fit_rates(plan, durations, _copy_rates(plan))

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        options = options or WriteOptions()
        context = TaskContext(progress, cancel)
        missing = self.missing_requirements()
        if missing:
            raise BackendUnavailableError(
                tr("Éléments manquants : {items}").format(items=join_list(missing))
            )
        problems = self.unsupported(plan)
        if problems:
            raise UnsupportedPlanError(problems)
        self._preflight(plan, assets_dir, out_dir)
        kit, encode, formats = _import_kit()
        videos = any(menu.video is not None for menu in plan.menus)
        if videos and plan.video_format is not VideoFormat.HD_720:  # before hours of encoding
            video_menu.check_disc(kit.Disc)
        context.report(tr("Analyse des sources"), 0.0)
        pages = self._popup_pages(kit, encode, plan, assets_dir)  # before writing anything
        plan, context, shows = self._slideshow_videos(plan, out_dir, options, context)
        left = False
        try:
            result = self._write_disc(
                kit, encode, formats, plan, assets_dir, out_dir, options, context, pages
            )
        finally:
            if shows is not None and not options.keep_work_dir:
                try:
                    remove_tree(shows)
                except OSError:
                    left = True
        if left:
            result = replace(result, warnings=(*result.warnings, _work_dir_left(shows)))
        return result

    def _write_disc(
        self,
        kit: Any,
        encode: Any,
        formats: Any,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        options: WriteOptions,
        context: TaskContext,
        pages: dict[int, PopupPage],
    ) -> WriteResult:
        """The writing of :meth:`write`, once the plan is checked: the clips of the movies (whose
        sources are there, slideshows included), the menus and the navigation files.
        """
        jobs = self._clip_jobs(plan, assets_dir, context)
        if any(menu.music is not None for menu in plan.menus):
            plan = self._measured_music(plan, context.scaled(0.0, _MUSIC_SHARE))
            context = context.scaled(_MUSIC_SHARE, 1.0)
        plan = self._measured_videos(plan, context)
        lead = 0.0  # the part of the bar that the measure of the loudness takes
        levels: list[str] = []  # what it could not do
        if plan.normalize_loudness:
            measured = measure_all(
                shutil.which("ffmpeg"), plan, jobs, context,
                encode_share=_ENCODE_SHARE, encode_cost=_encode_cost(jobs),
            )  # fmt: skip
            jobs, plan = measured.jobs, replace(plan, menus=measured.menus)
            lead, levels = measured.share, measured.notices
        if plan.video_quality is VideoQuality.FIT and not options.draft:
            jobs = _fitted(plan, jobs)  # the copies as estimated: measured once made

        out_dir.mkdir(parents=True, exist_ok=True)
        owns_work_dir = options.work_dir is None
        work_dir = options.work_dir or Path(tempfile.mkdtemp(prefix=".bdstyler-work-", dir=out_dir))
        work_dir.mkdir(parents=True, exist_ok=True)
        work_left = False
        # the titles that are declared beyond the standard: bdmvkit takes their rates while the
        # disc is made, and its index is given the disc's afterwards
        own_rates = any(
            title.video_rate is not None or title.declared_progressive for title in plan.titles
        )
        # and TrueHD, which bdmvkit does not know, while the disc is made
        truehd = any(audio.codec == "truehd" for title in plan.titles for audio in title.audio)
        try:
            with (
                declared_rates() if own_rates else nullcontext(),
                truehd_tracks() if truehd else nullcontext(),
            ):
                disc, notes, clips_end = self._build_disc(
                    kit, encode, formats, plan, jobs, assets_dir.resolve(), work_dir, options,
                    context, lead,
                )  # fmt: skip
                # the writing and the correction have the bar that the clips leave: the last fifth
                # of it, or less when the encoding of a refused copy has taken a part of that fifth
                later = _after_the_clips(context, clips_end)
                # bdmvkit encodes the menus here, without progress: a music takes its time; those
                # with a video behind them are encoded here by BDStyler, with progress
                writing = (
                    tr(
                        "Écriture du disque : menus et leur musique (cette étape peut durer "
                        "plusieurs minutes), listes de lecture, index…"
                    )
                    if any(menu.music is not None for menu in plan.menus)
                    else tr("Écriture du disque : listes de lecture, menus, index…")
                )
                later.report(writing, _ENCODE_SHARE)
                video_menus = video_menu.VideoMenus(
                    plan.menus, assets_dir=assets_dir.resolve(), work_dir=work_dir
                )
                try:
                    # bdmvkit's navigation and graphics, completed; the PlayLists it adds come after
                    rates = (
                        avchd.menu_rates(encode, formats) if plan.disc_type.avchd else nullcontext()
                    )
                    with (
                        rates,
                        kept_selection(),
                        whole_program_maps(),
                        bounded_graphics(),
                        played_in_turn(plan.sequences),  # before remembered_streams
                        menu_end.stopping_menus(plan.menus),
                        remembered_streams(out_dir, DiscLanguages.of(plan)) as relisted,
                        # after both: it completes what they write
                        resumable() if plan.resumes else nullcontext(),
                    ):
                        disc_720.write_disc(
                            disc,
                            plan,
                            out_dir,
                            draft=options.draft,
                            work_dir=work_dir,
                            context=later.scaled(_ENCODE_SHARE, _DISC_SHARE),
                            message=writing,
                            videos=video_menus,
                        )
                        if missed := video_menus.not_made():
                            names = join_list(missed)
                            raise BackendError(
                                tr(
                                    "bdmvkit n'a pas laissé encoder le fond vidéo de : {menus}."
                                ).format(menus=names)
                            )
                        if own_rates:  # the index says what the first title is: the disc's here
                            rate = (plan.frame_rate.numerator, plan.frame_rate.denominator)
                            declare_in_index(out_dir, formats.video_codes(rate))
                        popups = _popup_files(disc, formats, plan, pages, relisted)
                except kit.BdmvError as exc:
                    context.check()  # Ctrl+C in a console stops the ffmpeg of the library too
                    raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
            clips = self._fix_ats(out_dir, later)
            step = avchd.POPUP_STEP if plan.disc_type.avchd else None
            clips += write_popups(out_dir, popups, step=step)  # arrival times right already
            if plan.disc_type.avchd:  # last of all: every navigation file is there
                try:
                    avchd.finish(out_dir, min(title.number for title in plan.titles))
                except (OSError, avchd.AvchdError) as exc:
                    raise BackendError(
                        tr("Disque AVCHD impossible : {error}").format(error=exc)
                    ) from exc
        finally:
            if owns_work_dir and not options.keep_work_dir:
                try:
                    remove_tree(work_dir)  # even marked "read-only" (some Documents folders)
                except OSError:
                    work_left = True  # on failure, the caller tries again and says what stays
        context.report(tr("Dossier BDMV terminé"), 1.0)
        warnings = [tr(_DRAFT_WARNING)] if options.draft else []
        warnings += [*notes, *levels]
        if work_left:
            warnings.append(_work_dir_left(work_dir))
        return WriteResult(disc_dir=out_dir, clips=tuple(clips), warnings=tuple(warnings))

    # ------------------------------------------------------------------ steps
    def _preflight(self, plan: DiscPlan, assets_dir: Path, out_dir: Path) -> None:
        shows = [title.slideshow for title in plan.titles if title.slideshow is not None]
        problems = [
            tr("source introuvable : {source}").format(source=title.source)
            for title in plan.titles
            if title.slideshow is None and not title.source.is_file()
        ]
        problems += [
            tr("photo introuvable : {photo}").format(photo=slide.path)
            for show in shows
            for slide in show.slides
            if not slide.path.is_file()
        ]
        problems += [
            tr("musique introuvable : {music}").format(music=show.music)
            for show in shows
            if show.music is not None and not show.music.is_file()
        ]
        problems += [
            tr("sous-titres manquants : {asset}").format(asset=subtitle.asset)
            for title in plan.titles
            for subtitle in title.subtitles
            if subtitle.asset is not None and not (assets_dir / subtitle.asset).is_file()
        ]
        popups = [title.popup for title in plan.titles if title.popup is not None]
        for menu in [*plan.menus, *popups]:
            wanted = [menu.background]
            for button in menu.buttons:
                wanted += [button.images.normal, button.images.selected, button.images.activated]
            problems += [
                tr("image manquante : {name}").format(name=name)
                for name in wanted
                if not (assets_dir / name).is_file()
            ]
            if menu.music is not None and not menu.music.is_file():
                problems.append(tr("musique introuvable : {music}").format(music=menu.music))
            if menu.video is not None and not menu.video.is_file():
                problems.append(tr("vidéo de fond introuvable : {video}").format(video=menu.video))
        if problems:
            shown = join_list(problems[:5])
            others = len(problems) - 5
            more = (
                trn(" (+ {count} autre)", " (+ {count} autres)", others).format(count=others)
                if others > 0
                else ""
            )
            raise BackendError(
                tr("Préparation impossible : {shown}{more}").format(shown=shown, more=more)
            )
        if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
            raise BackendError(
                tr("Le dossier de sortie « {out_dir} » doit être vide ou absent.").format(
                    out_dir=out_dir
                )
            )

    def _slideshow_videos(
        self, plan: DiscPlan, out_dir: Path, options: WriteOptions, context: TaskContext
    ) -> tuple[DiscPlan, TaskContext, Path | None]:
        """The plan whose slideshows play the videos made of them
        (:mod:`bdstyler.bdmv.slideshow_clip`), in a work folder of ``out_dir`` (or of
        ``options.work_dir``) that the caller removes once the disc is written; and the context of
        what comes after. A plan without a slideshow is given as it is, and nothing is made
        (``None``).
        """
        shows = [title for title in plan.titles if title.slideshow is not None]
        if not shows:
            return plan, context, None
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:  # already checked by missing_requirements; safeguard
            raise BackendUnavailableError(
                tr("« ffmpeg » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
            )
        parent = options.work_dir or out_dir
        parent.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix=".bdstyler-work-slides-", dir=parent))
        try:
            seconds = sum(show.duration_s or 0.0 for show in shows)
            movies = sum(title.duration_s or 0.0 for title in plan.titles)
            cost = seconds * _SLIDESHOW_COST
            share = cost / (cost + movies) if movies > 0 else 0.0
            making = context.scaled(0.0, share)
            videos: dict[str, Path] = {}
            for index, title in enumerate(shows):
                video = folder / f"{title.number:03d}.mov"
                parts = folder / f"{title.number:03d}"
                parts.mkdir()
                assert title.slideshow is not None
                render_slideshow(
                    title.slideshow,
                    video,
                    parts,
                    name=title.name,
                    rate=plan.frame_rate,
                    size=plan.frame_size,
                    ffmpeg=ffmpeg,
                    context=making.scaled(index / len(shows), (index + 1) / len(shows)),
                )
                videos[title.source_id] = video
        except BaseException:
            if not options.keep_work_dir:
                shutil.rmtree(folder, ignore_errors=True)
            raise
        titles = tuple(
            replace(title, source=videos[title.source_id]) if title.source_id in videos else title
            for title in plan.titles
        )
        return replace(plan, titles=titles), context.scaled(share, 1.0), folder

    def _clip_jobs(self, plan: DiscPlan, assets_dir: Path, context: TaskContext) -> list[_ClipJob]:
        """Analyzes each source (once per file): video stream, tracks, duration."""
        infos: dict[Path, MediaInfo] = {}
        probings: dict[Path, tuple[str, ...]] = {}
        starts: dict[Path, FileStarts] = {}
        companions: dict[Path, Mapping[int, int]] = {}  # the TrueHD of each AC-3 core
        jobs: list[_ClipJob] = []
        for title in plan.titles:
            context.check()
            if title.source not in infos:
                infos[title.source] = self._probe(title.source)
                probings[title.source] = self._probing(title.source, infos[title.source])
            info = infos[title.source]
            if info.video is None:
                raise BackendError(
                    tr("« {title} » : {file} ne contient aucune piste vidéo.").format(
                        title=title.name, file=title.source.name
                    )
                )
            duration_ms = info.video.duration_ms or info.duration_ms
            if duration_ms <= 0:
                raise BackendError(
                    tr("« {title} » : durée de {file} inconnue.").format(
                        title=title.name, file=title.source.name
                    )
                )
            # a picture that comes late ends that much later on the clock of the editor
            _check_chapters(title, (info.video.end_ms or duration_ms) / 1000)
            _check_sound(title, info, plan.disc_type.avchd, bool(probings[title.source]))
            # a copy cannot turn pictures, and a phone often records its video turned: a forced
            # copy of it stops here, before anything is made; any other is not made, and the
            # title is encoded, which turns the pictures (:meth:`_copy_clip`)
            turned = 0
            if title.copy_video:
                if title.copy_unchecked:
                    self._check_upright(title, info.video.index)
                else:
                    turned = self._rotation(title.source, info.video.index)
            audio_streams = [stream.index for stream in info.audio]
            if title.source not in companions:
                companions[title.source] = self._companions(title.source, info)
            job = _ClipJob(
                title=title,
                video_stream=info.video.index,
                tracks=tuple(
                    _clip_track(title, audio, audio_streams, companions[title.source])
                    for audio in title.audio
                ),
                duration_s=duration_ms / 1000,
                subtitles=tuple(
                    _clip_subtitle(title, subtitle, info, assets_dir)
                    for subtitle in title.subtitles
                ),
                copy=title.copy_video,
                turned=turned,
                probing=probings[title.source],
                source_rate=(
                    None
                    if info.video.frame_rate is None
                    else Fraction(
                        info.video.frame_rate.numerator, info.video.frame_rate.denominator
                    )
                ),
            )
            # where the streams of the source start, for the PGS tracks that it copies
            if any(subtitle.stream is not None for subtitle in job.subtitles):
                if title.source not in starts:
                    starts[title.source] = self._starts(title.source, info)
                job = replace(job, starts=starts[title.source])
            taken = [track.stream for track in job.tracks if track.stream is not None]
            fps = (plan.frame_rate.numerator, plan.frame_rate.denominator)
            delay = self._probe_delay(title.source, taken)
            job = replace(
                job, late=delay.picture_s > 0, editor_s=delay.editor_s, picture_s=delay.picture_s
            )
            jobs.append(_late_picture(job, delay, fps))
        return jobs

    def _companions(self, source: Path, info: MediaInfo) -> Mapping[int, int]:
        """:func:`~bdstyler.encoders.ffprobe.truehd_cores`, a failure said as the writer says it."""
        try:
            return truehd_cores(source, info)
        except ProbeError as exc:
            raise BackendError(str(exc)) from exc

    def _popup_pages(
        self, kit: Any, encode: Any, plan: DiscPlan, assets_dir: Path
    ) -> dict[int, PopupPage]:
        """The pop-up menus of the movies, coded; one that the format does not allow stops here."""

        def picture(path: Path, size: tuple[int, int]) -> bytes:
            try:
                pixels: bytes = encode.picture(str(path), size)[2]
            except kit.BdmvError as exc:
                raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
            return pixels

        return read_popups(plan, assets_dir, picture)

    def _measured_music(self, plan: DiscPlan, context: TaskContext) -> DiscPlan:
        """The plan with the length of the music of each menu as measured just now (once per
        file), as it decodes: the clip of the menu is made of what it plays, which the header of
        a file can misstate by minutes (a raw AAC file, an MP3 of variable rate without a Xing
        header, a video used as a music). bdmvkit makes the clip of the menu that long, and "fit
        to disc" counts it; what the header says is kept beside (``MenuPlan.music_header_s``). A
        file without sound is refused here, before anything is encoded.
        """
        musics = len({menu.music for menu in plan.menus if menu.music is not None})
        lengths: dict[Path, tuple[float, float]] = {}  # as decoded, as the header says
        menus: list[MenuPlan] = []
        for menu in plan.menus:
            music = menu.music
            if music is None:
                menus.append(menu)
                continue
            context.check()
            if music not in lengths:
                info = self._probe_sound(music)  # before anything else reads the file
                if not info.audio:
                    raise BackendError(
                        tr("Menu « {menu} » : {file} ne contient aucune piste audio.").format(
                            menu=menu.name, file=music.name
                        )
                    )
                unknown = tr("Menu « {menu} » : durée de {file} inconnue.").format(
                    menu=menu.name, file=music.name
                )
                header = info.duration_ms / 1000
                done = len(lengths)
                try:
                    decoded = self._decoded_length(
                        music, header, context.scaled(done / musics, (done + 1) / musics)
                    )
                except FfmpegError as exc:
                    raise BackendError(f"{unknown} {exc}") from exc
                if decoded <= 0:
                    raise BackendError(unknown)
                if header > 0 and abs(decoded - header) <= _SAME_LENGTH_S:
                    decoded = header
                lengths[music] = decoded, header
            decoded, header = lengths[music]
            menus.append(replace(menu, music_s=decoded, music_header_s=header))
        return replace(plan, menus=tuple(menus))

    def _measured_videos(self, plan: DiscPlan, context: TaskContext) -> DiscPlan:
        """The plan with the length and the stream of the video behind each menu as measured just
        now (once per file): the clip of the menu is made from them, and "fit to disc" counts it.
        A file without a video, or one that no menu may read, is refused here, before anything is
        encoded.
        """
        found: dict[Path, MenuVideo] = {}
        menus: list[MenuPlan] = []
        for menu in plan.menus:
            video = menu.video
            if video is None:
                menus.append(menu)
                continue
            context.check()
            if video not in found:
                found[video] = self._probe_video(video)
            measured = found[video]
            menus.append(replace(menu, video_s=measured.duration_s, video_stream=measured.stream))
        return replace(plan, menus=tuple(menus))

    def _build_disc(
        self,
        kit: Any,
        encode: Any,
        formats: Any,
        plan: DiscPlan,
        jobs: Sequence[_ClipJob],
        assets_dir: Path,
        work_dir: Path,
        options: WriteOptions,
        context: TaskContext,
        lead: float,
    ) -> tuple[Any, list[str], float]:
        """Makes the clips of the movies — the copies first, then the encodings, refused copies
        included —, then fills a ``bdmvkit.Disc`` (movies first, in the order of the plan: their
        numbers); also returns what the user must know about the copies, and where the clips end
        on the progress bar. ``lead``: the part of the progress that the measure of the loudness
        has taken (:mod:`bdstyler.bdmv.writer_loudness`), before the clips: they share what is
        left of their own share (:class:`_ClipsBar`, which plans it again when a copy is refused).
        """
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:  # already checked by missing_requirements; safeguard
            raise BackendUnavailableError(
                tr("« ffmpeg » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
            )
        # The façade of bdmvkit knows the 1080 rates only: a 720 disc is filled at the one rate it
        # shares with them, and takes its own back when written (the clips are made at their own)
        fps = (
            disc_720.FACADE_RATE
            if plan.video_format is VideoFormat.HD_720
            else (plan.frame_rate.numerator, plan.frame_rate.denominator)
        )
        slugs = {menu.number: menu.slug for menu in plan.menus}
        notes: list[str] = []
        owned = [self._own_subtitles(ffmpeg, plan, job, work_dir, context, lead) for job in jobs]
        jobs = [each.job for each in owned]
        dropped = {each.job.title.number: each for each in owned}  # screens lost by an offset
        for each in owned:
            if not each.job.copy:  # those of a copy are said once it is made, or refused
                notes += each.lost
        disc = kit.Disc(
            first_play=_action(plan.first_play, slugs),
            title_key=_action(plan.top_menu, slugs) if plan.top_menu is not None else None,
        )
        made: dict[int, tuple[Path, tuple[float, ...]]] = {}  # number → clip, chapters
        psf: set[int] = set()  # numbers of the copies whose pictures are coded as interlaced
        waiting = list(jobs)  # movies not yet on the disc, in the order of the plan

        def add_ready() -> None:
            while waiting and waiting[0].title.number in made:
                job = waiting.pop(0)
                clip, chapters = made[job.title.number]
                own = job.title.video_rate  # a copy declared beyond the standard: its own
                rate = fps if own is None else (own.numerator, own.denominator)
                # 1080p at the disc's rate, told apart from the disc's 1080i: progressive pictures
                # that are coded so, which the clip itself tells (its source may be PsF, where the
                # analysis could not read its header)
                if job.title.declared_progressive and job.title.number not in psf:
                    rate = progressive_key(plan.frame_rate)
                self._add_title(kit, disc, job, clip, chapters, rate, slugs)

        # each movie takes a share of the progress proportional to its duration, a copy less
        copies = [job for job in jobs if job.copy]
        bar = _ClipsBar(lead, _encode_cost(jobs))
        encodings = [job for job in jobs if not job.copy]  # the titles to encode, so far
        measured: dict[int, int] = {}  # number → average rate of a copied video
        for number, job in enumerate(copies, 1):
            start = bar.position
            end = bar.copied(job.duration_s)
            clip = work_dir / f"title{job.title.number:02d}.m2ts"
            again = partial(  # the copy may be made a second time: more for the bar to take
                _plan_second_pass, bar, [*copies[number - 1 :], *encodings], job.duration_s
            )
            rewrite = partial(  # its first picture may be made an IDR picture: so may that
                _plan_idr_start,
                bar,
                [*copies[number:], *encodings],
                job.duration_s,
                later=_fold_cost(job),
            )
            outcome = self._copy_clip(
                encode, formats, ffmpeg, plan, _on_clip_clock(job), clip, context, start, end,
                again, rewrite,
            )  # fmt: skip
            name = job.title.name
            if isinstance(outcome, _Copy):
                start, end = bar.position, bar.spend(_fold_cost(job))
                self._fold_cores(formats, plan, job, clip, context, start, end)
                made[job.title.number] = (clip, outcome.chapters)
                measured[job.title.number] = outcome.video_bps
                notes += dropped[job.title.number].lost_if_copied
                if outcome.interlaced_coding:
                    psf.add(job.title.number)
                if outcome.idr is not None:  # the first thing that was done to the clip
                    notes.append(_idr_note(name, outcome.idr))
                if outcome.largest_shift >= _SHIFT_NOTED:
                    notes.append(
                        tr(
                            "« {name} » : vidéo copiée sans ré-encodage ; ses chapitres ont été "
                            "déplacés de {seconds:.3f} s au plus, sur ses images clés."
                        ).format(name=name, seconds=outcome.largest_shift)
                    )
                if outcome.open_gop:  # a place that no player has been tried with
                    notes.append(
                        trn(
                            "« {name} » : {count} chapitre est sur une image I qui n'est pas une "
                            "image IDR (GOP ouvert) ; pas essayé sur une platine.",
                            "« {name} » : {count} chapitres sont sur des images I qui ne sont pas "
                            "des images IDR (GOP ouvert) ; pas essayé sur une platine.",
                            outcome.open_gop,
                        ).format(name=name, count=outcome.open_gop)
                    )
                if outcome.repeated:
                    notes.append(_repeated_note(name, outcome))
                if outcome.overridden:  # what the user's risk takes upon itself, for their player
                    notes.append(
                        tr(
                            "« {name} » : copie forcée de la vidéo, malgré ce que l'examen d'une "
                            "copie lui reproche ({problems})."
                        ).format(name=name, problems=join_list(outcome.overridden))
                    )
            elif job.title.copy_unchecked:
                raise BackendError(self._forced_copy_failure(name, outcome))
            else:
                reasons = join_list(outcome.problems)
                # said now, not at the end: the encoding that follows takes as long as it takes
                context.report(
                    tr(
                        "Copie de la vidéo refusée ({problems}) : la vidéo de « {name} » va être "
                        "ré-encodée"
                    ).format(name=name, problems=reasons),
                    bar.position,
                )
                # that encoding was not in the plan of the bar: what is left of it is shared again
                encodings.append(replace(job, copy=False))
                bar.replan(_encode_cost([*copies[number:], *encodings]))
                notes.append(
                    tr(
                        "« {name} » : copie de la vidéo refusée après examen ({problems}) ; elle "
                        "a été ré-encodée."
                    ).format(name=name, problems=reasons)
                )
                notes += dropped[job.title.number].lost
                if outcome.forceable and (hint := forced_copy_hint(name)) is not None:
                    notes.append(hint)
        todo = [replace(job, copy=False) for job in jobs if job.title.number not in measured]
        if copies and plan.video_quality is VideoQuality.FIT and not options.draft:
            everything = [
                job if job.title.number in measured else replace(job, copy=False) for job in jobs
            ]
            rates = [measured.get(job.title.number) for job in everything]
            todo = [job for job in _fitted(plan, everything, rates) if not job.copy]
        add_ready()
        base, span = bar.position, bar.end - bar.position
        total = _encode_cost(todo)
        elapsed = 0.0
        for job in todo:
            start = base + span * elapsed / total
            elapsed += job.duration_s
            middle = base + span * elapsed / total
            clip = work_dir / f"title{job.title.number:02d}.m2ts"
            chapters = self._encode_clip(
                encode, formats, ffmpeg, plan, job, clip, options, context, start, middle
            )
            elapsed += _fold_cost(job)
            end = base + span * elapsed / total
            self._fold_cores(formats, plan, job, clip, context, middle, end)
            made[job.title.number] = (clip, chapters)
            add_ready()
        languages = DiscLanguages.of(plan)
        for menu in plan.menus:
            context.check()
            buttons = []
            for button in menu.buttons:
                action, audio, subtitle = _button_arguments(button, slugs, languages)
                buttons.append(
                    kit.MenuButton(
                        button.id,
                        button.rect.x,
                        button.rect.y,
                        str(assets_dir / button.images.selected),
                        activated=str(assets_dir / button.images.activated),
                        normal=str(assets_dir / button.images.normal),
                        action=action,
                        nav=_navigation(button),
                        audio=audio,
                        subtitle=subtitle,
                    )
                )
            # with music, bdmvkit makes the clip as long as the sound file, or as the length
            # chosen, and plays it again; with a video, the clip is made by video_menu
            sound: dict[str, Any] = {}
            background = assets_dir / menu.background
            looped = None
            if menu.music is not None:
                looped = self._looped_music(ffmpeg, menu, menu.music, work_dir, context)
                sound["music"] = str(looped)
                if menu.length_s is not None:
                    sound["seconds"] = menu.length_s
            if menu.video is not None:  # given to bdmvkit, so that the menu plays again
                background = menu.video
                if looped is not None and looped != menu.music and menu.length_s is None:
                    # the plays as written: a loop can lengthen each one (Opus brings its
                    # pre-skip again), which as many times the length of one would miss
                    sound["seconds"] = self._probe_sound(looped).duration_ms / 1000
                else:
                    sound["seconds"] = _clip_length(menu)
            try:
                disc.add_menu(
                    menu.slug,
                    str(background),
                    buttons,
                    fps=fps,
                    default=menu.default_button,
                    **sound,
                    **menu_end.end_arguments(menu, partial(_action, slugs=slugs)),
                )
            except kit.BdmvError as exc:
                raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
        declare_buttons(disc, plan.titles, partial(_action, slugs=slugs), languages)
        menu_end.hold_still_menus(disc, plan.menus)
        return disc, notes, bar.end

    def _own_subtitles(
        self,
        ffmpeg: str,
        plan: DiscPlan,
        job: _ClipJob,
        work_dir: Path,
        context: TaskContext,
        at: float,
    ) -> _OwnSubtitles:
        """``job`` with each PGS track of its source as a ``.sup`` file of the working folder,
        written the way BDStyler writes the tracks it draws (see the module): ffmpeg extracts
        them all in one read of the video, :func:`~bdstyler.bdmv.pgs.rewrite_pgs` gives them
        their timestamps — and their time offset: one file for each stream and offset that the
        tracks ask for, named as it has always been when the offset is 0. A video to copy whose
        picture comes after the start of its clip has a second file for each, ``-copy``, timed
        from there, and so has each track that BDStyler made (:meth:`_drawn_for_a_copy`). A job
        without a track to take from its video comes back with the others alone. ``at``: the
        progress where the clips begin (what the measure of the loudness has taken, 0 without
        it), so that the bar never goes back.

        Also returns what the user must know: the screens that an offset took out of the video.
        """
        # a copy starts its playlist on its first picture: what is timed before it, a player drops
        first_s = self._copy_start_s(job) if job.copy and job.subtitles else 0.0
        drawn_lost: list[str] = []
        if first_s > 0:
            job, drawn_lost = self._drawn_for_a_copy(plan, job, work_dir, first_s)
        wanted = list(
            dict.fromkeys((s.stream, s.offset_ms) for s in job.subtitles if s.stream is not None)
        )
        if not wanted:
            return _OwnSubtitles(job, [], drawn_lost)
        streams = list(dict.fromkeys(stream for stream, _ in wanted))
        title = job.title
        context.report(
            tr("Préparation des sous-titres PGS du film {number}/{count} : {name}").format(
                number=title.number, count=len(plan.titles), name=title.name
            ),
            at,
        )
        stem = f"title{title.number:02d}-pgs"
        extracted = {stream: work_dir / f"{stem}{stream}-source.sup" for stream in streams}
        ready = {
            (stream, offset): work_dir / f"{stem}{stream}{shifted_suffix(offset)}.sup"
            for stream, offset in wanted
        }
        # the picture and the sound of the clip, so that the subtitles keep their times with them
        clip = [job.video_stream, *(t.stream for t in job.tracks if t.stream is not None)]

        def extract(copied: list[int], decoded: list[int]) -> None:
            run_ffmpeg(
                pgs_extraction_command(
                    ffmpeg, title.source, extracted, copied, decoded, job.probing
                ),
                duration_s=job.duration_s,
                cancel=context.cancel,
            )

        def tries() -> Iterator[tuple[list[int], list[int]]]:
            """The streams of the clip that each try copies to nothing, and those it decodes."""
            yield clip, []
            # ffmpeg cannot copy, even to nothing, a sound whose sample rate it does not find,
            # one that starts after what it reads to analyze the file. Decoded to nothing, it
            # counts from the start of the file, as it does in the clip
            try:
                unknown = sounds_of_unknown_rate(title.source)
            except ToolError:
                unknown = frozenset()
            late = [stream for stream in clip if stream in unknown]
            if late:
                rest = [stream for stream in clip if stream not in unknown]
                yield rest, late
                yield rest, []  # a sound with no packet at all cannot be decoded either
            yield [], []  # the subtitles alone, which no sound can make fail

        try:
            for copied, decoded in tries():
                try:
                    extract(copied, decoded)
                    zero_s = _extraction_zero_s(
                        job.starts, [*copied, *decoded, *streams], extracted
                    )
                    if (copied or decoded) and _long_before(
                        job.starts, [*copied, *decoded], zero_s
                    ):
                        # ffmpeg takes the first picture or sound for a jump of the clock, and
                        # moves it back with the subtitles after it: alone, they keep their times
                        extract([], [])
                        zero_s = _extraction_zero_s(job.starts, streams, extracted)
                    break
                except FfmpegError:
                    if not copied and not decoded:
                        raise
        except FfmpegError as exc:
            raise BackendError(
                tr(
                    "« {title} » : les sous-titres PGS de {file} n'ont pas pu être extraits "
                    "({error})."
                ).format(title=title.name, file=title.source.name, error=exc)
            ) from exc
        base_ms = _extraction_lead_ms(job.starts, clip, zero_s)

        def written(stream: int, offset: int, out: Path, first_s: float) -> list[str]:
            """Writes into ``out`` the track of ``stream`` shifted by ``offset``, and returns what
            the user must know of it."""
            try:
                stats = rewrite_pgs(
                    extracted[stream],
                    out,
                    plan.frame_size,
                    offset_ms=offset,
                    end_s=job.clip_s,
                    base_ms=base_ms,
                    first_s=first_s,
                )
            except PgsError as exc:
                raise BackendError(
                    tr(
                        "« {title} » : la piste de sous-titres PGS (flux {stream}) de {file} "
                        "est illisible ({error})."
                    ).format(title=title.name, stream=stream, file=title.source.name, error=exc)
                ) from exc
            if not stats.lost:
                return []
            number = next(
                k
                for k, each in enumerate(job.subtitles, 1)
                if (each.stream, each.offset_ms) == (stream, offset)
            )
            track = job.title.subtitles[number - 1]
            return [lost_note(title.number, number, track.language, offset, stats.lost)]

        copies: dict[tuple[int, int], Path] = {}
        lost: list[str] = []
        lost_if_copied: list[str] = list(drawn_lost)
        for stream, offset in wanted:
            context.check()
            found = written(stream, offset, ready[stream, offset], 0.0)
            lost += found
            if first_s > 0:
                copies[stream, offset] = out = ready[stream, offset].with_name(
                    f"{stem}{stream}{shifted_suffix(offset)}-copy.sup"
                )
                found = written(stream, offset, out, first_s)
            lost_if_copied += found
        for stream in streams:
            extracted[stream].unlink(missing_ok=True)
        subtitles = tuple(
            subtitle
            if subtitle.stream is None
            else _ClipSubtitle(
                sup=ready[subtitle.stream, subtitle.offset_ms],
                copy_sup=copies.get((subtitle.stream, subtitle.offset_ms)),
            )
            for subtitle in job.subtitles
        )
        return _OwnSubtitles(replace(job, subtitles=subtitles), lost, lost_if_copied)

    def _copy_start_s(self, job: _ClipJob) -> float:
        """When the first picture of a copy of the video of ``job`` comes in its clip (s), where
        its playlist starts: the delay of its picture, plus what ffmpeg leaves out of a video
        that does not start on a key picture, which its clip starts on all the same.
        """
        return job.picture_s + (key_lead_s(job.title.source, job.video_stream) or 0.0)

    def _drawn_for_a_copy(
        self, plan: DiscPlan, job: _ClipJob, work_dir: Path, first_s: float
    ) -> tuple[_ClipJob, list[str]]:
        """``job`` with, for each subtitle track that BDStyler made (from a text, or the pictures
        of a DVD), the file of a copy whose first picture comes ``first_s`` after the start of its
        clip: a second one, that the encoding of the same title does not take. Also returns what
        the user must know: the screens that a negative offset takes before that first picture.
        """
        subtitles = list(job.subtitles)
        lost: list[str] = []
        for position, subtitle in enumerate(subtitles):
            if subtitle.sup is None:
                continue
            out = work_dir / f"title{job.title.number:02d}-sub{position + 1}-copy.sup"
            track = job.title.subtitles[position]
            try:
                stats = rewrite_pgs(
                    subtitle.sup, out, plan.frame_size, first_s=first_s, carried_ms=track.offset_ms
                )
            except PgsError as exc:  # the file is BDStyler's own: it says why, and what
                raise BackendError(str(exc)) from exc
            if stats.lost:
                number = position + 1
                lost.append(
                    lost_note(job.title.number, number, track.language, track.offset_ms, stats.lost)
                )
            subtitles[position] = replace(subtitle, copy_sup=out)
        return replace(job, subtitles=tuple(subtitles)), lost

    def _looped_music(
        self, ffmpeg: str, menu: MenuPlan, music: Path, work_dir: Path, context: TaskContext
    ) -> Path:
        """The sound file of the clip of ``menu``, written into the working folder (the first
        audio track of its ``music`` as the disc plays it, :data:`_AS_PLAYED`, in FLAC).

        With neither a length chosen nor a fade: the music played as many times in a row as it
        takes to last :data:`MUSIC_AT_LEAST_S`; the music itself when once is enough — unless the
        disc brings its loudness to a level (:attr:`MenuPlan.music_gain_db`, since 1.3.0): the
        gain is written into the file, which is then made even for one play, ``bdmvkit`` having
        no gain of its own to give; and unless its header says a length far from what it decodes
        to (:data:`_HEADER_OFF_S`), which bdmvkit would give the clip.

        With a length chosen (:attr:`MenuPlan.length_s`, since 2.8.0): the music repeated and cut
        there, its fades at the two ends. With fades only: those whole plays, the fade-out ending
        with the last one.

        What is repeated or faded is one play of the music, decoded into PCM first, never the file
        of the user: a file made of several put end to end (a chained Ogg, concatenated files)
        repeats its first part only, and the filters start again where the format of a sound
        changes, the fades with them. Its length is counted to the sample: the plays of a short
        music are thousands, whose errors would add up.
        """
        length = menu.music_s  # measured by _measured_music
        gain = menu.music_gain_db
        level = [] if gain is None else [volume_filter(gain)]
        heard = [*_AS_PLAYED, *level]
        looped = work_dir / f"menu{menu.number:02d}-music.flac"
        chosen = None if length is None else menu.length_s
        fades = menu.fade_in_s > 0 or menu.fade_out_s > 0
        plays = 1
        if chosen is None:
            total = _clip_length(menu)  # whole plays of the music
            plays = 1 if total is None or not length else round(total / length)
            header = menu.music_header_s
            misstated = header is not None and abs(header - (length or 0.0)) > _HEADER_OFF_S
            if plays == 1 and not fades:
                if gain is None and not misstated:
                    return music
                self._write_music(
                    ffmpeg, menu, music, looped, context,
                    loops=0, filters=heard, duration_s=length or 0.0,
                )  # fmt: skip
                return looped
        play = work_dir / f"menu{menu.number:02d}-play.wav"
        most = None if chosen is None else chosen + 1  # no more of it than the clip takes
        self._write_music(
            ffmpeg, menu, music, play, context, filters=heard, cut_s=most,
            duration_s=min(length or 0.0, most) if most is not None else length or 0.0,
        )  # fmt: skip
        try:  # no progress of its own: it takes a moment
            one = self._decoded_length(play, length or 0.0, TaskContext(cancel=context.cancel))
        except FfmpegError as exc:
            raise _music_not_repeated(menu, exc) from exc
        if one <= 0:
            raise BackendError(
                tr("Menu « {menu} » : durée de {file} inconnue.").format(
                    menu=menu.name, file=music.name
                )
            )
        if chosen is None:
            loops, total = plays - 1, one * plays  # the fade-out ends with the last play
        else:
            loops, total = math.ceil(chosen / one) + 1, chosen  # a play to spare for -t
        self._write_music(
            ffmpeg, menu, play, looped, context, loops=loops,
            filters=_fades(menu, total), cut_s=chosen, duration_s=total,
        )  # fmt: skip
        play.unlink(missing_ok=True)
        return looped

    def _write_music(
        self,
        ffmpeg: str,
        menu: MenuPlan,
        source: Path,
        target: Path,
        context: TaskContext,
        *,
        filters: list[str],
        duration_s: float,
        loops: int | None = None,
        cut_s: float | None = None,
    ) -> None:
        """Writes into ``target``, a FLAC or WAV file, the first audio track of ``source`` through
        ``filters``, played ``loops`` more times after the first and cut at ``cut_s``;
        ``duration_s``: what it lasts, for the progress.
        """
        repeat = [] if loops is None else ["-stream_loop", str(loops)]
        chain = ["-af", ",".join(filters)] if filters else []
        cut = [] if cut_s is None else ["-t", f"{cut_s:.3f}"]
        codec = ["flac"] if target.suffix == ".flac" else ["pcm_s24le", "-rf64", "auto"]
        try:
            run_ffmpeg(
                [
                    ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
                    *repeat, *SOUND_INPUT, "-i", str(source),
                    "-map", "0:a:0", *chain, *cut, "-c:a", *codec, str(target),
                ],
                duration_s=duration_s,
                cancel=context.cancel,
            )  # fmt: skip
        except FfmpegError as exc:
            raise _music_not_repeated(menu, exc) from exc

    def _copy_clip(
        self,
        encode: Any,
        formats: Any,
        ffmpeg: str,
        plan: DiscPlan,
        job: _ClipJob,
        clip: Path,
        context: TaskContext,
        start: float,
        end: float,
        again: Callable[[bool], tuple[float, float]],
        rewrite: Callable[[], tuple[float, float]] | None = None,
    ) -> _Copy | _Refused:
        """Copies the video of ``job`` into ``clip`` and examines the copy: its chapters and
        its rate, or why it cannot go onto the disc (the clip is then deleted). A forced copy
        (``TitlePlan.copy_unchecked``) is held to what the disc declares of its video only, and
        says what it skips. A copy that nothing keeps from the disc but two chapters on the same
        key picture, because the I pictures that open its GOPs lack the parameter sets, is made
        a second time (:meth:`_repeat_parameter_sets`) — even if the checks that a forced copy
        skips refuse it, for the second copy tells whether forcing would keep it.

        A forced copy of a video that does not start on an IDR picture whose chapters would meet
        on one key picture is refused at once, whatever the conversion would do
        (:meth:`_refuse_before_conversion`): as ffmpeg made it if no key picture lacks the
        parameter sets, otherwise as the second copy makes it, before that one is converted (the
        second copy is made first, for it may part the chapters). Otherwise, a video that does
        not start on an IDR picture has its first picture made one, if the copy is forced
        (:meth:`_start_on_idr`), and the clip is examined again; one that is not forced is
        refused as it always was, and told that forcing it would keep it if the module that
        makes the picture an IDR picture finds nothing in the way. A video whose first picture
        lacks the parameter sets, which the module needs, is copied a second time first.

        ``start``, ``end``: the part of the progress that the copy takes; ``again``: plans the bar
        for a second pass and gives its part (whether the title is encoded after it all the same:
        see :func:`_plan_second_pass`); ``rewrite``: plans the bar for the first picture made an
        IDR picture and gives its part (:func:`_plan_idr_start`; by default the bar is not moved).
        """
        title = job.title
        if job.turned:  # nothing is made of it: the encoding that follows turns the pictures
            return _Refused((_turned_reason(job.turned),))
        message = tr("Copie de la vidéo du film {number}/{count} : {name}").format(
            number=title.number, count=len(plan.titles), name=title.name
        )
        context.report(message, start)
        try:
            scan = self._copy_and_scan(
                encode, formats, ffmpeg, plan, job, clip, context, (start, end), message
            )
        except FfmpegError as exc:
            clip.unlink(missing_ok=True)
            return _Refused((tr("ffmpeg n'a pas pu la copier : {error}").format(error=exc),))
        except VideoCopyError as exc:
            clip.unlink(missing_ok=True)
            return _Refused((str(exc),))
        except BaseException:
            clip.unlink(missing_ok=True)  # partial clip of a canceled copy
            raise
        forced = title.copy_unchecked
        peak = max_video_bps(title, plan.disc_type)
        later = rewrite or (lambda: (end, end))
        if (early := self._refuse_before_conversion(clip, plan, job, scan, peak)) is not None:
            return early
        head = self._start_on_idr(ffmpeg, plan, job, clip, context, later, scan, forced)
        first, scan = scan, head.scan  # the copy as ffmpeg made it, and as it stands now

        def align(scan: VideoScan, head: _Head) -> ChapterAlignment:
            # A copy that is not forced is not touched: the chapters it would have, if forcing it
            # made its first picture an IDR picture, are those of the clip that starts on it.
            would = not forced and not scan.starts_with_idr and head.why is None
            aligned = align_chapters(title.chapters, scan, rebased=would and not head.unprobed)
            return _as_typed(job, aligned)

        aligned = align(scan, head)
        why_not: str | None = None  # the second copy was made, and could not be kept
        repeated = False
        merged = aligned.merged is not None and bool(scan.entries_without_parameters)
        for_start = head.parameters  # (the head is the one of the clip that is copied again)
        if (merged or head.parameters) and (
            # nothing else keeps the copy from the disc, forced: the sets are all it lacks (or all
            # of them, a video cut before its first IDR picture having none at all)
            not scan.parameter_sets
            or not copy_problems(
                scan,
                plan.rate_of(title),
                peak,
                plan.video_format,
                True,
                idr_start=True,
                off_standard=title.video_rate is not None,
                avchd=plan.disc_type.avchd,
            )
        ):
            # Not forced, and refused by what a forced copy skips: the second pass cannot change
            # that (it must find the same of the new clip), the title is encoded after it.
            encoded = not forced and bool(
                copy_problems(
                    scan,
                    plan.rate_of(title),
                    peak,
                    plan.video_format,
                    off_standard=title.video_rate is not None,
                    avchd=plan.disc_type.avchd,
                )
            )
            second, why_not = self._repeat_parameter_sets(
                encode, formats, ffmpeg, plan, job, clip, context, partial(again, encoded), first
            )
            if second is not None:
                # the conversion of the second clip is the whole work that the first early look
                # spared: its chapters are known now that the sets are written
                early = self._refuse_before_conversion(clip, plan, job, second, peak, repeated=True)
                if early is not None:
                    return early
                repeated = True
                head = self._start_on_idr(ffmpeg, plan, job, clip, context, later, second, forced)
                scan = head.scan
                aligned = align(scan, head)
        problems = copy_problems(
            scan,
            plan.rate_of(title),
            peak,
            plan.video_format,
            forced,
            idr_start=head.why is not None,
            off_standard=title.video_rate is not None,
            avchd=plan.disc_type.avchd,
        )
        if head.already_idr:
            problems.append(
                tr(
                    "sa première image est une image IDR, mais le premier paquet de transport "
                    "ne dit pas qu'un lecteur peut y commencer (l'indicateur d'accès aléatoire "
                    "manque)"
                )
            )
        elif head.why is not None:
            problems.append(
                tr(
                    "ne commence pas par une image IDR, et sa première image ne peut pas en "
                    "devenir une : {reason}"
                ).format(reason=head.why)
            )
            if head.parameters and why_not is not None and not merged:
                problems.append(
                    tr("ces jeux de paramètres n'ont pas pu y être répétés : {reason}").format(
                        reason=why_not
                    )
                )
        problems += _merged_problems(aligned, scan, why_not)
        if problems:
            # forcing the copy takes it if only what a forced copy skips refuses it, the first
            # picture can be made an IDR picture, and its field pictures can be joined; it is not
            # suggested above the rate of a DVD
            try:
                forceable = (
                    not forced
                    and not (plan.disc_type.avchd and _over_dvd_rate(scan, peak, job.duration_s))
                    and aligned.merged is None
                    and head.why is None
                    and not head.unprobed
                    and not copy_problems(
                        scan,
                        plan.rate_of(title),
                        peak,
                        plan.video_format,
                        True,
                        idr_start=True,
                        off_standard=title.video_rate is not None,
                        avchd=plan.disc_type.avchd,
                    )
                    and not (
                        scan.field_pictures
                        and field_pairs_problem(clip, plan.rate_of(title), context=context)
                    )
                )
            finally:
                clip.unlink(missing_ok=True)
            return _Refused(tuple(problems), forceable, aligned.merged is not None)
        skipped = (
            copy_problems(
                scan,
                plan.rate_of(title),
                peak,
                plan.video_format,
                off_standard=title.video_rate is not None,
                avchd=plan.disc_type.avchd,
            )
            if forced
            else []
        )
        if scan.field_pictures:  # a disc has both fields of a frame in one PES packet
            try:
                join_field_pairs(clip, plan.rate_of(title), context=context.scaled(*later()))
            except VideoCopyError as exc:
                clip.unlink(missing_ok=True)
                return _Refused((str(exc),))
            except BaseException:
                clip.unlink(missing_ok=True)  # a clip half rewritten
                raise
        rate = round(scan.video_bytes * 8 / job.duration_s)
        return _Copy(
            aligned.times,
            rate,
            aligned.largest_shift,
            tuple(skipped),
            aligned.open_gop,
            repeated,
            merged and repeated,
            for_start and repeated,
            head.idr,
            scan.sps is not None and not scan.sps.frame_mbs_only,
        )

    @staticmethod
    def _refuse_before_conversion(
        clip: Path,
        plan: DiscPlan,
        job: _ClipJob,
        scan: VideoScan,
        peak: int,
        *,
        repeated: bool = False,
    ) -> _Refused | None:
        """The refusal that a forced copy would end with for two chapters on the same key picture,
        given before the clip is converted (:meth:`_start_on_idr`), whose work would be for
        nothing: it rewrites the whole stretch that is numbered again, which is the whole film
        where it has no other IDR picture, and the copy a second time with the parameter sets
        written takes as long as the first. ``None``: the copy goes on as it was.

        What the chapters will be is known without the conversion: the clip that it makes has the
        key pictures of ``scan`` and the first picture, which starts it, and
        :func:`scan_after_idr_start` gives them (the counts that the refusal quotes are theirs).
        The second copy changes none of them when no key picture lacks the parameter sets
        (``entries_without_parameters``); a copy that has such pictures is not looked at here, for
        the sets may part the chapters: it is made a second time, and this look is given the
        second clip (``repeated``), which the writer keeps only if it has the sets everywhere
        (:func:`repeat_problem`), before it is converted. A scan that still has such pictures
        is left to the usual way, as the first one is. The first picture is looked at, as the
        conversion does (:func:`first_picture_refusal`): a refusal of the module is told by the
        usual way, with its reason, and only the lack of parameter sets in front of the first
        picture of the first copy does not stop this one (the second copy gives them, and no
        chapter moves). Of the second clip nothing is expected to be in the way: any refusal
        leaves it to the usual way, whose words are those of the conversion's own refusal.
        """
        title = job.title
        if (
            not title.copy_unchecked
            or scan.starts_with_idr
            or not scan.pictures
            or scan.start_pts is None
            or scan.entries_without_parameters
        ):
            return None
        after = scan_after_idr_start(scan)
        aligned = _as_typed(job, align_chapters(title.chapters, after))
        if aligned.merged is None:
            return None
        refusal = first_picture_refusal(clip)  # an error that stops the copy is the user's to know
        if refusal is not None and (repeated or not refusal.parameters):
            return None
        problems = copy_problems(
            scan,
            plan.rate_of(title),
            peak,
            plan.video_format,
            True,
            idr_start=True,
            off_standard=title.video_rate is not None,
            avchd=plan.disc_type.avchd,
        )
        problems += _merged_problems(aligned, after, None)
        clip.unlink(missing_ok=True)
        return _Refused(tuple(problems), False, True)

    def _start_on_idr(
        self,
        ffmpeg: str,
        plan: DiscPlan,
        job: _ClipJob,
        clip: Path,
        context: TaskContext,
        window: Callable[[], tuple[float, float]],
        scan: VideoScan,
        forced: bool,
    ) -> _Head:
        """Makes the first picture of ``clip``, whose examination is ``scan``, an IDR picture if
        it is not one and the copy is forced (:func:`make_first_picture_idr`, after the copy is
        made and before the correction of the arrival times, which sets every one of them from the
        PCR), then examines the clip again: its first picture has other numbers, the leading
        pictures are gone. A clip that starts on an IDR picture is as it was, and a copy that is
        not forced is never touched: it is looked at (:func:`first_picture_refusal`) to tell
        whether forcing it would keep it. ``window``: plans the bar and gives its part.

        The module has one error that has to be named: a refusal is a reason, in words, and the
        clip is as it was. An :class:`OSError` (the disk, a file held open on Windows) is no
        refusal and goes on as the error that it is, the clip as the module left it; a
        cancellation removes the clip, as any canceled copy does.

        A clip with no readable picture has no first picture to look at: it is refused for that
        alone (:func:`copy_problems`).
        """
        if scan.starts_with_idr or not scan.pictures:
            return _Head(scan)
        try:
            refusal = first_picture_refusal(clip)
        except OSError:
            raise
        except Exception:
            if forced:
                raise  # an error that the copy cannot go on from is the user's to be told
            return _Head(scan, unprobed=True)  # an advice that fails is no reason to stop
        if refusal is not None:
            return _Head(
                scan,
                why=refusal.reason,
                parameters=refusal.parameters,
                already_idr=refusal.already_idr,
            )
        if not forced:
            return _Head(scan)
        title = job.title
        begin, finish = window()
        middle = begin + (finish - begin) * _IDR_WORK_SHARE
        message = tr(
            "Début de la vidéo du film {number}/{count} : {name}, la première image devient une "
            "image IDR"
        ).format(number=title.number, count=len(plan.titles), name=title.name)
        try:
            context.report(message, begin)
            done = make_first_picture_idr(
                clip,
                ffmpeg=ffmpeg,
                progress=context.window(begin, middle, message),
                check=context.check,
            )
            return _Head(scan_video(clip, context=context.scaled(middle, finish)), done)
        except IdrStartRefused as exc:
            return _Head(
                scan, why=exc.reason, parameters=exc.parameters, already_idr=exc.already_idr
            )
        except VideoCopyError as exc:  # the new clip is not readable: the module does not do that
            return _Head(scan, why=str(exc))  # (the clip goes with the refusal, as any other)
        except OSError:
            raise
        except BaseException:
            clip.unlink(missing_ok=True)  # a canceled copy leaves no clip
            raise

    def _copy_and_scan(
        self,
        encode: Any,
        formats: Any,
        ffmpeg: str,
        plan: DiscPlan,
        job: _ClipJob,
        clip: Path,
        context: TaskContext,
        window: tuple[float, float],
        message: str,
        *,
        repeat_headers: bool = False,
    ) -> VideoScan:
        """Makes ``clip`` as the copy of the video of ``job`` and reads its video stream:
        ffmpeg takes the first half of ``window``, the part of the progress that the pass has,
        the examination the rest. A clip that is not made, or not readable, raises.
        """
        start, end = window
        middle = start + (end - start) * _COPY_MUX_SHARE
        command = _clip_command(
            encode,
            formats,
            ffmpeg,
            job,
            clip,
            fps=(plan.frame_rate.numerator, plan.frame_rate.denominator),
            draft=False,
            video_format=plan.video_format,
            repeat_headers=repeat_headers,
            disc=plan.disc_type,
        )
        run_ffmpeg(
            command,
            duration_s=job.duration_s,
            on_fraction=context.window(start, middle, message),
            cancel=context.cancel,
        )
        return scan_video(clip, context=context.scaled(middle, end))

    def _repeat_parameter_sets(
        self,
        encode: Any,
        formats: Any,
        ffmpeg: str,
        plan: DiscPlan,
        job: _ClipJob,
        clip: Path,
        context: TaskContext,
        again: Callable[[], tuple[float, float]],
        first: VideoScan,
    ) -> tuple[VideoScan | None, str | None]:
        """Makes ``clip`` a second time, the parameter sets of the stream written ahead of each
        of its key pictures (:data:`_REPEAT_HEADERS`), and gives what the examination of the new
        clip reads: the clip stays, replacing the first, if :func:`repeat_problem` finds that
        nothing else changed from ``first``. Otherwise nothing, and why (for the user): the clip is
        then of no use — the chapters stay refused — and is left as it is.

        The sets that ffmpeg repeats are those of the header of the stream, the first of the
        stream: a stream whose parameter sets change cannot have them repeated, and the filters
        take out the ones that stand in its pictures (what :func:`repeat_problem` finds if the
        header did not hold them all).
        """
        if first.sps_changes:
            return None, tr("les paramètres de séquence changent en cours de film")
        title = job.title
        message = tr(
            "Copie de la vidéo du film {number}/{count} : {name}, jeux de paramètres répétés "
            "aux images clés"
        ).format(number=title.number, count=len(plan.titles), name=title.name)
        window = again()
        context.report(message, window[0])
        try:
            second = self._copy_and_scan(
                encode,
                formats,
                ffmpeg,
                plan,
                job,
                clip,
                context,
                window,
                message,
                repeat_headers=True,
            )
        except FfmpegError as exc:
            return None, tr("ffmpeg n'a pas pu refaire la copie : {error}").format(error=exc)
        except VideoCopyError as exc:
            return None, str(exc)
        except BaseException:
            clip.unlink(missing_ok=True)  # partial clip of a canceled copy
            raise
        reason = repeat_problem(first, second)
        return (second, None) if reason is None else (None, reason)

    @staticmethod
    def _forced_copy_failure(name: str, refused: _Refused) -> str:
        """What stops the compilation when a copy that the user forced cannot go onto the disc:
        why, and what to do — encoding it all the same is not for the writer to decide.
        """
        text = forced_copy_impossible(name, refused.problems)
        if refused.chapters:
            text += " " + tr(
                "Éloignez les chapitres cités l'un de l'autre (d'au moins l'écart entre deux "
                "images clés de la vidéo) ou supprimez-en un."
            )
        return text

    def _encode_clip(
        self,
        encode: Any,
        formats: Any,
        ffmpeg: str,
        plan: DiscPlan,
        job: _ClipJob,
        clip: Path,
        options: WriteOptions,
        context: TaskContext,
        start: float,
        end: float,
    ) -> tuple[float, ...]:
        """Encodes the clip of ``job`` and returns the chapter times of the clip, each on the
        picture that the chapter editor shows at its instant (:meth:`_on_shown_pictures`).
        """
        title = job.title
        message = tr("Encodage du film {number}/{count} : {name}").format(
            number=title.number, count=len(plan.titles), name=title.name
        )
        context.report(message, start)
        fps = (plan.frame_rate.numerator, plan.frame_rate.denominator)
        job = self._on_shown_pictures(job, fps, ffmpeg, context)
        command = _clip_command(
            encode, formats, ffmpeg, job, clip, fps=fps, draft=options.draft,
            high=plan.video_quality is VideoQuality.HIGH, video_format=plan.video_format,
            disc=plan.disc_type,
        )  # fmt: skip
        try:
            run_ffmpeg(
                command,
                duration_s=job.duration_s,
                on_fraction=context.window(start, end, message),
                cancel=context.cancel,
            )
        except FfmpegError as exc:
            clip.unlink(missing_ok=True)
            raise BackendError(
                tr("Encodage de « {name} » impossible — {error}").format(name=title.name, error=exc)
            ) from exc
        except BaseException:
            clip.unlink(missing_ok=True)  # partial clip of a canceled encoding
            raise
        return job.title.chapters

    def _on_shown_pictures(
        self, job: _ClipJob, fps: tuple[int, int], ffmpeg: str, context: TaskContext
    ) -> _ClipJob:
        """``job``, a movie to encode, with each chapter on the picture of the disc that shows what
        the chapter editor shows at its instant: the picture that the editor shows is asked of
        ffmpeg (:func:`~bdstyler.encoders.ffmpeg.picture_times`), then placed as the encoding
        places it (:func:`_disc_picture`), and the key frame of the chapter goes on it. Where it
        cannot be told, or comes long after the instant (:data:`_NEARBY_S`), the chapter stays
        where :func:`_on_clip_clock` puts it. A chapter placed goes neither on the first picture
        of the clip, where the chapter at 0 is, nor on that of an earlier one.
        """
        timed = _on_clip_clock(job)
        if not any(time > 0 for time in job.title.chapters):
            return timed
        rate = Fraction(fps[0], fps[1])
        pick = job.title.frame_pick
        first: Fraction | None = None  # the first picture of the video, when it is needed
        if job.late or pick > 1:
            opening = self._picture_times(job, 0.0, 1, ffmpeg, context)
            first = opening.first if opening.first is not None else next(iter(opening.shown), None)
            if first is None:
                return timed
        nearby = max(_NEARBY_S, 1.5 / float(job.source_rate)) if job.source_rate else _NEARBY_S
        last = math.ceil(Fraction(f"{job.clip_s:.3f}") * rate) - 1  # of the clip
        taken = 0  # the picture of the chapter before
        chapters: list[float] = []
        for asked, moved in zip(job.title.chapters, timed.title.chapters, strict=True):
            if asked <= 0:
                chapters.append(asked)
                continue
            # where the time of the editor itself falls: the first picture of the disc from there,
            # which the key frame of this time is on
            picture = math.ceil(Fraction(f"{moved:.6f}") * rate)
            shown = self._picture_times(job, asked, pick, ffmpeg, context).shown
            time = _kept(shown, first, job.source_rate, pick) if shown else None
            if time is None or time - Fraction(f"{asked:.6f}") > nearby:
                taken = max(taken + 1, picture)
                chapters.append(moved)
                continue
            found = _disc_picture(job, time, first or Fraction(0), fps)
            # the first picture of the video is held from the start of the clip
            picture = min(found, max(1, picture)) if time == first else found
            taken = max(taken + 1, min(picture, last))
            # down to the microsecond, as bdmvkit writes the key frame times
            chapters.append(math.floor(taken * 1_000_000 / rate) / 1_000_000)
        return replace(timed, title=replace(timed.title, chapters=tuple(chapters)))

    def _picture_times(
        self, job: _ClipJob, time_s: float, count: int, ffmpeg: str, context: TaskContext
    ) -> PictureTimes:
        """:func:`~bdstyler.encoders.ffmpeg.picture_times` of the video of ``job``; no time when
        ffmpeg cannot say it (the chapter is then left at its instant: the encoding, which reads
        the same file next, is what says why a file cannot be read).
        """
        try:
            return picture_times(
                job.title.source,
                time_s,
                stream=job.video_stream,
                count=count,
                ffmpeg=ffmpeg,
                timeout=_CHAPTER_TIMEOUT_S,
                cancel=context.cancel,
            )
        except (FfmpegError, ProcessTimeout):
            return PictureTimes(first=None, shown=())

    def _fold_cores(
        self,
        formats: Any,
        plan: DiscPlan,
        job: _ClipJob,
        clip: Path,
        context: TaskContext,
        start: float,
        end: float,
    ) -> None:
        """Folds into each TrueHD of the clip of ``job`` the AC-3 core that ffmpeg wrote on a PID
        of its own (:func:`~bdstyler.bdmv.truehd.interleave`), before bdmvkit reads the clip.
        ``start`` and ``end``: the part of the progress bar that it takes.
        """
        cores = {
            CORE_PID + k: formats.AUDIO_PID + k
            for k, track in enumerate(job.tracks)
            if track.core is not None
        }
        if not cores:
            return
        title = job.title
        message = tr("Assemblage du TrueHD et de son cœur AC-3 du film {number}/{count} : {name}")
        message = message.format(number=title.number, count=len(plan.titles), name=title.name)
        context.report(message, start)
        try:
            interleave(clip, cores, context.window(start, end, message))
        except (TrueHdError, OSError) as exc:
            raise BackendError(
                tr("Assemblage du TrueHD de « {name} » impossible — {error}").format(
                    name=title.name, error=exc
                )
            ) from exc

    def _add_title(
        self,
        kit: Any,
        disc: Any,
        job: _ClipJob,
        clip: Path,
        chapters: Sequence[float],
        fps: tuple[int, int],
        slugs: dict[int, str],
    ) -> None:
        title = job.title
        try:
            number = disc.add_title(
                str(clip),
                fps=fps,
                chapters=list(chapters),
                audio=[declared_track(a) for a in title.audio],
                subtitles=[subtitle.language for subtitle in title.subtitles],
                default_subtitle=title.default_subtitle,
                end=_action(title.end, slugs),
            )
        except kit.BdmvError as exc:
            raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
        if number != title.number:  # invariant: movies numbered in the order of the plan
            raise BackendError(
                tr("Numérotation incohérente : film {planned} → {written}").format(
                    planned=title.number, written=number
                )
            )

    def _fix_ats(self, out_dir: Path, context: TaskContext) -> list[Path]:
        clips = sorted((out_dir / "BDMV" / "STREAM").glob("*.m2ts"))
        span = 1.0 - _DISC_SHARE
        for position, clip in enumerate(clips):
            sub = context.scaled(
                _DISC_SHARE + span * position / len(clips),
                _DISC_SHARE + span * (position + 1) / len(clips),
            )
            try:
                delays = early_sound(clip)  # or libbluray drops the start of the sound
                patch = partial(delay_sound, delays=delays) if delays else None
                rewrite_ats(clip, context=sub, patch=patch)
                declare_menu_streams(clip)  # or FFmpeg, in Kodi, takes a menu for a sound
            except AtsError as exc:
                raise BackendError(
                    tr("Correction des ATS impossible pour {name} : {error}").format(
                        name=clip.name, error=exc
                    )
                ) from exc
            except PsiError as exc:
                raise BackendError(str(exc)) from exc
        return clips

    # ------------------------------------------------------------------ analysis
    def _probe(self, source: Path) -> MediaInfo:
        try:
            return probe_media(source)
        except ProbeError as exc:
            raise BackendError(str(exc)) from exc

    def _probing(self, source: Path, info: MediaInfo) -> tuple[str, ...]:
        """What ffmpeg is told before ``source`` to find every sound of it: in a transport
        stream, a sound that starts late has no sample rate that a first look finds, and ffmpeg
        cannot copy it (:func:`~bdstyler.encoders.ffprobe.late_sound_probing`).
        """
        if "mpegts" not in (info.container or "").split(","):
            return ()
        return late_sound_probing(source)

    def _starts(self, source: Path, info: MediaInfo) -> FileStarts:
        """:attr:`_ClipJob.starts` of ``source``."""
        if not has_own_clock(info.container):
            return FileStarts()
        try:
            return file_starts(source)
        except ProbeError as exc:
            raise BackendError(str(exc)) from exc

    def _probe_delay(self, source: Path, audio_streams: Sequence[int]) -> PictureDelay:
        """How late the picture of ``source`` comes in a clip that takes ``audio_streams``."""
        try:
            return probe_delay(source, audio_streams)
        except ProbeError as exc:
            raise BackendError(str(exc)) from exc

    def _probe_sound(self, music: Path) -> MediaInfo:
        """:meth:`_probe` of the music of a menu: ``probe_sound``."""
        try:
            return probe_sound(music)
        except ProbeError as exc:
            raise BackendError(str(exc)) from exc

    def _decoded_length(self, music: Path, header_s: float, context: TaskContext) -> float:
        """The length (s) of the music of a menu as it decodes (:func:`sound_length`);
        ``header_s``: what its header says, for the progress.
        """
        return sound_length(
            music,
            duration_s=header_s,
            cancel=context.cancel,
            on_fraction=context.window(0.0, 1.0, tr("Analyse des sources")),
        )

    def _probe_video(self, video: Path) -> MenuVideo:
        """:meth:`_probe` of the video behind a menu: ``probe_menu_video``."""
        try:
            return probe_menu_video(video)
        except ProbeError as exc:
            raise BackendError(str(exc)) from exc

    def _check_upright(self, title: TitlePlan, stream: int) -> None:
        """Refuses a forced copy of a video that its file says to turn, as a phone records upright
        or upside down: encoding it turns the pictures, a copy would show them as they are stored.
        (A copy that is not forced is encoded instead: :meth:`_clip_jobs`.)
        """
        degrees = self._rotation(title.source, stream)
        if degrees:
            raise BackendError(forced_copy_impossible(title.name, [_turned_reason(degrees)]))

    def _rotation(self, source: Path, stream: int) -> int:
        try:
            return probe_rotation(source, stream)
        except ProbeError as exc:
            raise BackendError(str(exc)) from exc
