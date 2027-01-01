"""Import of a video into a title: analysis, tracks, chapters, reports."""

from __future__ import annotations

import dataclasses
import shutil
import subprocess
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.core import media_import
from bdstyler.core.media_import import (
    Analysis,
    analyze,
    analyze_all,
    audio_tracks_for,
    chapters_for,
    describe_title,
    keeping_fades,
    menu_music,
    menu_video,
    new_title,
    refreshed_fields,
    remeasured_videos,
    subtitle_tracks_for,
    summarize,
    title_status,
)
from bdstyler.encoders.ffprobe import MenuVideo, ProbeError
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    AudioMode,
    AudioStreamInfo,
    Background,
    BackgroundKind,
    Chapter,
    Deinterlace,
    EncodingMode,
    FieldOrder,
    FrameRate,
    MediaInfo,
    Menu,
    MenuMusic,
    Project,
    ScanType,
    SourceChapter,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    TrackSelection,
    VideoFormat,
    VideoStreamInfo,
)
from bdstyler.tasks import BackendUnavailableError, OperationCancelled, TaskContext

FILM = Path("films/film.mkv")


def media(**changes: object) -> MediaInfo:
    """A compliant movie (H.264 + AC-3) with a TrueHD track, subtitles and chapters."""
    info = MediaInfo(
        path=FILM,
        container="matroska,webm",
        duration_ms=3_600_000,
        size_bytes=8_000_000_000,
        video=VideoStreamInfo(
            index=0,
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_23_976,
            pixel_format="yuv420p",
        ),
        audio=[
            AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000, language="fre"),
            AudioStreamInfo(index=2, codec="truehd", channels=8, language="eng", title="VO"),
        ],
        subtitles=[SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre")],
        chapters=[
            SourceChapter(time_ms=0, title="Début"),
            SourceChapter(time_ms=1_200_000, title=""),
            SourceChapter(time_ms=1_200_000, title="doublon"),
            SourceChapter(time_ms=9_000_000, title="après la fin"),
        ],
    )
    for name, value in changes.items():
        setattr(info, name, value)
    return info


class TestAnalyze:
    def test_success(self) -> None:
        analysis = analyze(FILM, probe=lambda path: media())
        assert analysis.info is not None and analysis.error is None
        assert analysis.report is not None and analysis.report.video is not None

    def test_tool_errors_are_captured_not_raised(self) -> None:
        def broken(path: Path) -> MediaInfo:
            raise ProbeError("fichier abîmé")

        analysis = analyze(FILM, probe=broken)
        assert (analysis.info, analysis.error, analysis.report) == (None, "fichier abîmé", None)
        assert not analysis.tool_missing

        def missing(path: Path) -> MediaInfo:
            raise BackendUnavailableError("ffprobe introuvable")

        analysis = analyze(FILM, probe=missing)
        assert analysis.error == "ffprobe introuvable" and analysis.tool_missing

    def test_programming_errors_are_not_hidden(self) -> None:
        def bug(path: Path) -> MediaInfo:
            raise TypeError("bogue")

        with pytest.raises(TypeError):
            analyze(FILM, probe=bug)

    def test_default_probe_is_looked_up_at_call_time(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(media_import, "probe_media", lambda path: media())
        assert analyze(FILM).info is not None


class TestAnalyzeAll:
    def test_each_file_in_order_with_its_share(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(media_import, "probe_media", lambda path: media(path=path))
        reports: list[tuple[str, float]] = []
        context = TaskContext(progress=lambda text, share: reports.append((text, share)))
        paths = [Path("a.mkv"), Path("b.mkv"), Path("c.mkv"), Path("d.mkv")]
        analyses = analyze_all(paths, context)
        assert [analysis.path for analysis in analyses] == paths
        assert reports == [
            ("Analyse de « a.mkv » (1 sur 4)…", 0.0),
            ("Analyse de « b.mkv » (2 sur 4)…", 0.25),
            ("Analyse de « c.mkv » (3 sur 4)…", 0.5),
            ("Analyse de « d.mkv » (4 sur 4)…", 0.75),
        ]

    def test_a_single_file_is_not_counted(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(media_import, "probe_media", lambda path: media())
        reports: list[str] = []
        analyze_all([FILM], TaskContext(progress=lambda text, share: reports.append(text)))
        assert reports == ["Analyse de « film.mkv »…"]

    def test_without_a_context(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(media_import, "probe_media", lambda path: media())
        assert len(analyze_all([FILM, FILM])) == 2

    @pytest.mark.parametrize("stop_after", [0, 1, 2])
    def test_a_stop_is_heard_between_files_and_after_the_last(
        self, monkeypatch: pytest.MonkeyPatch, stop_after: int
    ) -> None:
        probed: list[Path] = []
        monkeypatch.setattr(
            media_import, "probe_media", lambda path: probed.append(path) or media()
        )
        checks = iter(range(stop_after + 1))
        context = TaskContext(cancel=lambda: next(checks) == stop_after)
        with pytest.raises(OperationCancelled):
            analyze_all([Path("a.mkv"), Path("b.mkv")], context)
        assert probed == [Path("a.mkv"), Path("b.mkv")][:stop_after]


class TestFromMediaToTitle:
    def test_every_audio_track_is_selected_the_first_by_default(self) -> None:
        tracks = audio_tracks_for(media())
        assert [(t.stream_index, t.enabled, t.default, t.language) for t in tracks] == [
            (1, True, True, "fre"),
            (2, True, False, "eng"),
        ]
        assert tracks[0].label == "AC-3 5.1 · 448 kb/s · 48 kHz · fre"
        assert tracks[1].label == "VO"  # the title of the stream, when there is one

    def test_burnable_subtitles_are_checked_the_others_listed(self) -> None:
        info = media(
            subtitles=[
                SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
                SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
                SubtitleStreamInfo(index=5, codec="dvd_subtitle", language="ger"),
                SubtitleStreamInfo(index=6, codec="dvb_subtitle", language="spa"),
                SubtitleStreamInfo(index=7, codec="xsub", language="ita"),
                SubtitleStreamInfo(index=8, codec="eia_608", language="eng"),
            ]
        )
        tracks = subtitle_tracks_for(info)
        assert [(t.stream_index, t.enabled, t.language, t.path) for t in tracks] == [
            (3, True, "fre", None),
            (4, True, "eng", None),
            (5, True, "ger", None),  # DVD pictures: converted to PGS (EXPERIMENTAL)
            (6, True, "spa", None),  # DVB pictures too
            (7, False, "ita", None),  # DivX pictures: not converted
            (8, False, "eng", None),
        ]
        assert not any(t.default for t in tracks)

    def test_a_forced_track_is_shown_at_start(self) -> None:
        info = media(
            subtitles=[
                SubtitleStreamInfo(index=3, codec="xsub", forced=True),  # cannot be burned
                SubtitleStreamInfo(index=4, codec="subrip", language="fre"),
                SubtitleStreamInfo(index=5, codec="subrip", language="fre", forced=True),
                SubtitleStreamInfo(index=6, codec="ass", language="eng", forced=True),
            ]
        )
        assert [t.default for t in subtitle_tracks_for(info)] == [False, False, True, False]

    def test_source_chapters_are_cleaned(self) -> None:
        chapters = chapters_for(media())
        assert [(c.time_ms, c.name) for c in chapters] == [(0, "Début"), (1_200_000, "Chapitre 2")]

    def test_new_title_carries_the_analysis(self) -> None:
        title = new_title(FILM, Analysis(FILM, info=media()))
        assert (title.name, title.source_path) == ("film", FILM)
        assert title.media is not None and len(title.audio_tracks) == 2
        assert len(title.subtitle_tracks) == 1 and len(title.chapters) == 2

    def test_new_title_without_analysis_is_bare(self) -> None:
        for analysis in (None, Analysis(FILM, error="échec")):
            title = new_title(FILM, analysis)
            assert title.media is None and title.audio_tracks == [] and title.chapters == []


class TestRefresh:
    def test_valid_user_choices_are_kept(self) -> None:
        title = new_title(FILM, Analysis(FILM, info=media()))
        title.audio_tracks = [TrackSelection(stream_index=2, language="eng")]
        title.chapters = [Chapter(time_ms=5_000)]
        fields = refreshed_fields(title, media())
        assert set(fields) == {"media"}

    @pytest.mark.parametrize("default", [1, 2], ids=["a sound by default", "the core by default"])
    def test_the_core_that_held_nothing_goes_and_the_other_choices_stay(self, default: int) -> None:
        """Up to 2.11.0, the analysis of a Blu-ray stream listed a stereo AC-3 for the core of a
        TrueHD that has none: analyzing again keeps what the user chose for the real tracks.
        """
        truehd = AudioStreamInfo(index=1, codec="truehd", channels=6)
        nothing = AudioStreamInfo(index=2, codec="ac3")
        stereo = AudioStreamInfo(
            index=3, codec="ac3", channels=2, bit_rate=192_000, channel_layout="stereo"
        )
        old = dataclasses.replace(media(audio=[truehd, nothing, stereo]), container="mpegts")
        title = new_title(FILM, Analysis(FILM, info=old))
        title.audio_tracks = [
            TrackSelection(stream_index=1, language="fra", label="VF", audio_mode=AudioMode.KEEP),
            TrackSelection(stream_index=2, enabled=False),
            TrackSelection(stream_index=3, enabled=False, language="eng", label="Commentary"),
        ]
        title.audio_tracks[default - 1].default = True
        new = dataclasses.replace(old, audio=[truehd, stereo])
        tracks = refreshed_fields(title, new)["audio_tracks"]
        assert [(t.stream_index, t.enabled, t.label, t.default) for t in tracks] == [
            (1, True, "VF", True),
            (3, False, "Commentary", False),
        ]
        assert tracks[0].audio_mode is AudioMode.KEEP

    def test_a_real_core_that_is_gone_rebuilds_the_tracks(self) -> None:
        truehd = AudioStreamInfo(index=1, codec="truehd", channels=6)
        core = AudioStreamInfo(
            index=2, codec="ac3", channels=6, bit_rate=640_000, channel_layout="5.1(side)"
        )
        old = dataclasses.replace(media(audio=[truehd, core]), container="mpegts")
        title = new_title(FILM, Analysis(FILM, info=old))
        title.audio_tracks[0].label = "VF"
        new = dataclasses.replace(old, audio=[truehd])
        assert [t.label for t in refreshed_fields(title, new)["audio_tracks"]] != ["VF"]

    def test_stale_selections_are_rebuilt_and_missing_chapters_imported(self) -> None:
        title = new_title(FILM)  # title never analyzed
        title.audio_tracks = [TrackSelection(stream_index=7)]  # stream that does not exist
        fields = refreshed_fields(title, media())
        assert set(fields) == {"media", "audio_tracks", "subtitle_tracks", "chapters"}
        assert [t.stream_index for t in fields["audio_tracks"]] == [1, 2]

    def test_subtitle_files_added_by_hand_survive_a_new_analysis(self) -> None:
        title = new_title(FILM)  # never analyzed, but an SRT was added
        title.subtitle_tracks = [
            SubtitleTrack(path=Path("film.fr.srt"), language="fre", default=True)
        ]
        tracks = refreshed_fields(title, media())["subtitle_tracks"]
        assert [(t.stream_index, t.path) for t in tracks] == [
            (3, None),
            (None, Path("film.fr.srt")),
        ]
        assert [t.default for t in tracks] == [False, True]  # only one track at startup

    def test_a_file_without_subtitles_keeps_the_srt_files_untouched(self) -> None:
        title = new_title(FILM)
        title.subtitle_tracks = [SubtitleTrack(path=Path("film.srt"))]
        assert "subtitle_tracks" not in refreshed_fields(title, media(subtitles=[]))


class TestOnADvd:
    """A DVD (AVCHD) takes neither a video above 16 Mbit/s nor a DTS sound as they are."""

    @staticmethod
    def above_the_rate() -> MediaInfo:
        info = media(audio=[media().audio[0]])
        assert info.video is not None
        info.video.bit_rate = 38_000_000
        return info

    @staticmethod
    def with_a_dts() -> MediaInfo:
        dts = AudioStreamInfo(index=1, codec="dts", channels=6, bit_rate=1_509_000)
        return media(audio=[dts])

    @pytest.mark.parametrize("info", [above_the_rate(), with_a_dts()], ids=["video", "sound"])
    def test_what_a_blu_ray_takes_and_a_dvd_converts(self, info: MediaInfo) -> None:
        title = new_title(FILM, Analysis(FILM, info=info))
        assert title_status(title, None, VideoFormat.HD_1080) == ("✓", "conforme")
        assert title_status(title, None, VideoFormat.HD_1080, avchd=True) == (
            "↻",
            "à convertir",
        )

    @pytest.mark.parametrize(
        ("codec", "profile", "name"),
        [("mpeg2video", "Main", "MPEG-2"), ("vc1", "Advanced", "VC-1")],
        ids=["MPEG-2", "VC-1"],
    )
    def test_a_video_that_a_dvd_does_not_carry_is_converted(
        self, codec: str, profile: str, name: str
    ) -> None:
        info = media(audio=[media().audio[0]])
        assert info.video is not None
        info.video.codec, info.video.profile = codec, profile
        title = new_title(FILM, Analysis(FILM, info=info))
        assert title_status(title, None, VideoFormat.HD_1080)[0] == "✓"
        assert title_status(title, None, VideoFormat.HD_1080, avchd=True)[0] == "↻"
        reason = f"codec {name} non admis sur un disque AVCHD (H.264 seul)"
        assert reason in "\n".join(describe_title(title, avchd=True))
        assert "AVCHD" not in "\n".join(describe_title(title))

    @pytest.mark.parametrize(
        ("codec", "bit_rate", "reason"),
        [
            ("hevc", 8_000_000, "codec HEVC non admis sur un disque AVCHD (H.264 seul)"),
            ("h264", 45_000_000, "débit 45.0 Mb/s (16 Mb/s au plus sur un disque AVCHD)"),
        ],
        ids=["HEVC", "45 Mbit/s"],
    )
    def test_the_report_gives_the_limits_of_a_dvd_not_those_of_a_blu_ray(
        self, codec: str, bit_rate: int, reason: str
    ) -> None:
        info = media(audio=[media().audio[0]])
        assert info.video is not None
        info.video.codec, info.video.bit_rate = codec, bit_rate
        info.video.profile = "Main" if codec == "hevc" else info.video.profile
        title = new_title(FILM, Analysis(FILM, info=info))
        text = "\n".join(describe_title(title, avchd=True))
        assert f"— à convertir : {reason}\n" in text
        assert "MPEG-2 ou VC-1" not in text and "40 Mb/s" not in text

    def test_an_unknown_rate_above_it_by_the_size_is_converted(self) -> None:
        info = media(audio=[media().audio[0]])
        assert info.video is not None
        info.video.bit_rate = None
        info.size_bytes, info.duration_ms = 17_000_000_000, 7_200_000
        title = new_title(FILM, Analysis(FILM, info=info))
        assert title_status(title, None, VideoFormat.HD_1080, avchd=True)[0] == "↻"
        assert "débit estimé à" in "\n".join(describe_title(title, avchd=True))

    def test_the_summary_of_an_import_counts_it_so(self) -> None:
        analyses = [Analysis(FILM, info=self.with_a_dts())]
        assert summarize(analyses) == "1 titre ajouté — 1 conforme"
        assert summarize(analyses, avchd=True) == "1 titre ajouté — 1 à convertir"

    def test_the_report_says_why(self) -> None:
        title = new_title(FILM, Analysis(FILM, info=self.above_the_rate()))
        text = "\n".join(describe_title(title, avchd=True))
        assert "— à convertir : débit 38.0 Mb/s (16 Mb/s au plus sur un disque AVCHD)\n" in text
        title = new_title(FILM, Analysis(FILM, info=self.with_a_dts()))
        text = "\n".join(describe_title(title, avchd=True))
        assert "— encodée en AC-3 6 canaux (un disque AVCHD ne porte pas de DTS)" in text
        assert "AVCHD" not in "\n".join(describe_title(title))


class TestPresentation:
    def test_status(self) -> None:
        assert title_status(new_title(FILM)) == ("?", "non analysé")
        conformant = media(audio=[media().audio[0]])
        assert title_status(new_title(FILM, Analysis(FILM, info=conformant))) == ("✓", "conforme")
        assert title_status(new_title(FILM, Analysis(FILM, info=media()))) == ("↻", "à convertir")
        no_video = media(video=None)
        assert title_status(new_title(FILM, Analysis(FILM, info=no_video)))[0] == "✗"

    def test_report_of_an_unanalyzed_title(self) -> None:
        lines = describe_title(new_title(FILM))
        assert lines[0] == f"Fichier : {FILM}" and "Non analysé" in lines[1]

    def test_report_says_what_will_happen_to_each_stream(self) -> None:
        title = new_title(FILM, Analysis(FILM, info=media()))
        text = "\n".join(describe_title(title))
        assert "matroska,webm · 1:00:00 · 8,0 Go" in text
        assert "Vidéo : H.264 High@4.1 · 1920×1080 · 23.976p — conforme — ré-encodée" in text
        assert "Audio #1 : AC-3 5.1 · 448 kb/s · 48 kHz · fre — copiée telle quelle" in text
        assert "Audio #2 : TrueHD 7.1 · 48 kHz · eng — encodée en AC-3 6 canaux (TrueHD" in text
        assert "Sous-titres #3 : PGS · fre — repris tels quels" in text
        assert "pas encore gravés" not in text
        assert "Chapitres dans le fichier : 4" in text

    def test_report_marks_unselected_tracks_and_forced_transcoding(self) -> None:
        title = new_title(FILM, Analysis(FILM, info=media()))
        title.audio_tracks[1].enabled = False
        title.encoding = EncodingMode.TRANSCODE
        text = "\n".join(describe_title(title))
        assert "Audio #2 : TrueHD 7.1 · 48 kHz · eng — non retenue" in text
        assert "— conforme\n" in text + "\n" and "ré-encodée quand même" not in text

    @pytest.mark.parametrize(
        ("mode", "rate", "fate"),
        [
            (
                EncodingMode.AUTO,
                None,
                "conforme — ré-encodée quand même (la copie est une option expérimentale)",
            ),
            (
                EncodingMode.REMUX,
                None,
                "conforme — copiée sans ré-encodage (1920×1080 progressif à 23.976 i/s) "
                "si son examen le permet (expérimental)",
            ),
            (
                EncodingMode.REMUX,
                FPS_23_976,
                "conforme — copiée sans ré-encodage (1920×1080 progressif à 23.976 i/s) "
                "si son examen le permet (expérimental)",
            ),
            (
                EncodingMode.REMUX,
                FPS_25,
                "conforme — ré-encodée, copie impossible : cadence de 23.976 i/s, celle du "
                "disque est de 25 i/s ; il faut un disque 1080p à 23.976 i/s, à régler dans "
                "la fenêtre de compilation",
            ),
        ],
    )
    def test_report_says_whether_the_video_is_copied(
        self, mode: EncodingMode, rate: FrameRate | None, fate: str
    ) -> None:
        title = new_title(FILM, Analysis(FILM, info=media()))
        title.encoding = mode
        lines = describe_title(title, rate)
        assert f"Vidéo : H.264 High@4.1 · 1920×1080 · 23.976p — {fate}" in lines

    def test_a_video_to_convert_is_not_said_copied(self) -> None:
        info = media()
        assert info.video is not None
        info.video.codec = "hevc"
        title = new_title(FILM, Analysis(FILM, info=info))
        title.encoding = EncodingMode.REMUX
        line = next(line for line in describe_title(title, FPS_23_976) if line.startswith("Vidéo"))
        assert "— à convertir : codec HEVC non admis" in line and "copi" not in line

    def test_report_says_that_the_sounds_past_the_thirty_second_are_left_out(self) -> None:
        sounds = [AudioStreamInfo(index=n, codec="ac3", channels=2) for n in range(1, 35)]
        title = new_title(FILM, Analysis(FILM, info=media(audio=sounds, subtitles=[])))
        assert all(track.enabled for track in title.audio_tracks)
        lines = [line for line in describe_title(title) if line.startswith("Audio #")]
        ignored = [line.split(" : ")[0] for line in lines if line.endswith("— ignorée")]
        assert ignored == ["Audio #33", "Audio #34"] and len(lines) == 34

    def test_report_lists_file_notes(self) -> None:
        title = new_title(FILM, Analysis(FILM, info=media(audio=[])))
        assert "Remarque : aucune piste audio : un silence sera ajouté" in describe_title(title)

    def test_summary_of_an_import(self) -> None:
        conformant = media(audio=[media().audio[0]])
        analyses = [
            Analysis(Path("a.mkv"), info=conformant),
            Analysis(Path("b.mkv"), info=media()),
            Analysis(Path("c.mkv"), error="ffprobe introuvable"),
        ]
        assert summarize(analyses) == (
            "3 titres ajoutés — 1 conforme, 1 à convertir, 1 non analysé. ffprobe introuvable"
        )
        assert summarize([Analysis(Path("a.mkv"), info=conformant)]) == (
            "1 titre ajouté — 1 conforme"
        )

    def test_summary_of_videos_that_filled_slots(self) -> None:
        conformant = media(audio=[media().audio[0]])
        analyses = [Analysis(Path(name), info=conformant) for name in ("a.mkv", "b.mkv", "c.mkv")]
        assert summarize(analyses, filled=3) == "3 emplacements remplis — 3 conformes"
        assert summarize(analyses, filled=1) == (
            "1 emplacement rempli, 2 titres ajoutés — 3 conformes"
        )

    def test_a_title_without_a_video_is_a_free_slot(self) -> None:
        slot = Title(name="Épisode 1")
        assert title_status(slot) == ("○", "vidéo à choisir")
        assert describe_title(slot)[0].startswith("Emplacement libre : choisissez sa vidéo")


def at_rate(rate: FrameRate | None, **video: object) -> MediaInfo:
    """The compliant movie of :func:`media` at ``rate`` (``video``: other changes of its video)."""
    info = media(audio=[media().audio[0]])
    assert info.video is not None
    info.video.frame_rate = rate
    info.video.average_frame_rate = rate  # its pictures come at that rate
    for name, value in video.items():
        setattr(info.video, name, value)
    return info


def cadence_line(lines: list[str]) -> str | None:
    """The line of a report about the rate of the video, if it has one."""
    found = [line for line in lines if line.startswith("Cadence :")]
    assert len(found) <= 1
    return found[0] if found else None


FROM_25 = (
    "Cadence : 25 i/s convertis en 23.976 i/s pour le disque — images supprimées au rythme de "
    "1 par seconde (une sur 24), léger à-coup à chaque fois."
)


class TestTheRateOfTheVideo:
    """The report says what becomes of a video that is not at the rate of the disc, with the
    numbers of the plan's warning.
    """

    @pytest.mark.parametrize(
        ("source", "disc", "expected"),
        [
            (FPS_25, FPS_23_976, FROM_25),
            (
                FPS_23_976,
                FPS_25,
                "Cadence : 23.976 i/s convertis en 25 i/s pour le disque — images dupliquées au "
                "rythme de 1 par seconde (une sur 23), léger à-coup à chaque fois.",
            ),
            (
                FrameRate(50),
                FPS_25,
                "Cadence : 50 i/s convertis en 25 i/s pour le disque — une image sur deux "
                "supprimée à intervalles réguliers, la moitié des positions du mouvement est "
                "perdue. Le choix « 1080i natif (expérimental) » du titre garde tout le "
                "mouvement.",
            ),
            (
                FrameRate(48000, 1001),
                FPS_23_976,
                "Cadence : 47.952 i/s convertis en 23.976 i/s pour le disque — une image sur "
                "deux supprimée à intervalles réguliers, la moitié des positions du mouvement "
                "est perdue.",  # no fields on a disc at 23.976: the choice is not pointed to
            ),
            (
                FrameRate(60),
                FPS_25,
                "Cadence : 60.000 i/s convertis en 25 i/s pour le disque — images supprimées au "
                "rythme de 35 par seconde, en avançant tantôt de 2 tantôt de 3 images de la "
                "source ; mouvement par pas inégaux, saccade visible.",
            ),
            (
                FrameRate(24),
                FPS_23_976,
                "Cadence : 24 i/s convertis en 23.976 i/s pour le disque — une image supprimée "
                "toutes les 42 s environ, imperceptible.",
            ),
        ],
    )
    def test_what_is_done_is_said_with_the_numbers(
        self, source: FrameRate, disc: FrameRate, expected: str
    ) -> None:
        assert cadence_line(report_of(at_rate(source), disc)) == expected

    def test_a_title_analysed_before_the_average_was_kept_is_told_to_be_analysed_again(
        self,
    ) -> None:
        # twice the rate of the disc: the plan chooses nothing without the average rate (the
        # filter alone does, with possibly uneven steps), so the line promises no regular intervals
        info = at_rate(FrameRate(60), average_frame_rate=None)
        line = cadence_line(report_of(info, FPS_29_97))
        assert line is not None
        assert line.startswith(
            "Cadence : 60.000 i/s convertis en 29.97 i/s pour le disque — une image de la "
            "source sur 2 environ est gardée"
        )
        assert line.endswith(
            "analysez de nouveau le fichier pour un choix à intervalles réguliers."
        )
        assert "1080i natif" not in line  # the choice refuses a title without the average
        steady = cadence_line(report_of(at_rate(FrameRate(60)), FPS_29_97))
        assert (
            steady is not None and "une image sur deux supprimée à intervalles réguliers" in steady
        )

    def test_the_line_comes_after_the_video_and_before_the_fields(self) -> None:
        info = interlaced_media()  # 25 i/s interlaced, on a disc at 23.976
        lines = report_of(info, FPS_23_976)
        video = next(i for i, line in enumerate(lines) if line.startswith("Vidéo :"))
        assert lines[video + 1] == FROM_25
        assert lines[video + 2] == DEINTERLACED

    @pytest.mark.parametrize("mode", list(EncodingMode))
    @pytest.mark.parametrize("compliant", [True, False], ids=["compliant", "to convert"])
    def test_it_is_said_whatever_the_verdict_and_the_way_the_video_is_encoded(
        self, mode: EncodingMode, compliant: bool
    ) -> None:
        info = at_rate(FPS_25) if compliant else at_rate(FPS_25, codec="hevc")
        # a copy is refused for the rate, so the video is encoded and converted in every case
        assert cadence_line(report_of(info, FPS_23_976, encoding=mode)) == FROM_25

    def test_a_video_at_the_rate_of_the_disc_is_not_said_converted(self) -> None:
        assert cadence_line(report_of(at_rate(FPS_25), FPS_25)) is None
        assert cadence_line(report_of(at_rate(FPS_23_976), FPS_23_976)) is None

    def test_a_rate_that_the_file_does_not_tell_is_not_said(self) -> None:
        assert cadence_line(report_of(at_rate(None), FPS_25)) is None

    def test_a_disc_that_is_left_out_says_nothing(self) -> None:
        assert cadence_line(report_of(at_rate(FPS_25), None)) is None

    def test_a_title_that_is_not_analysed_or_without_a_video_or_a_slot_says_nothing(self) -> None:
        assert cadence_line(describe_title(new_title(FILM), FPS_23_976)) is None
        assert cadence_line(report_of(media(video=None), FPS_23_976)) is None
        assert cadence_line(describe_title(Title(name="Épisode 1"), FPS_23_976)) is None

    def test_a_video_that_is_copied_as_it_is_is_not_converted(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # a copy is refused for a rate that is not the disc's, so this does not arise today; if a
        # later release lets one through, the report does not say that the copy is converted
        monkeypatch.setattr(
            "bdstyler.bdmv.plan.check_copy",
            lambda video, disc_rate=None, video_format=None, unchecked=False, avchd=False: (),
        )
        lines = report_of(interlaced_media(), FPS_23_976, encoding=EncodingMode.REMUX)
        assert "copiée sans ré-encodage" in "\n".join(lines)
        assert cadence_line(lines) is None

    def test_a_copy_that_the_rate_refuses_is_encoded_and_converted(self) -> None:
        lines = report_of(interlaced_media(), FPS_23_976, encoding=EncodingMode.REMUX)
        assert "ré-encodée, copie impossible : " in "\n".join(lines)
        assert "cadence de 25 i/s, celle du disque est de 23.976 i/s" in "\n".join(lines)
        assert cadence_line(lines) == FROM_25

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", ["en", "de", "es", "it"])
    def test_the_line_is_translated(self, name: str) -> None:
        def line() -> str:
            # file, container, video, then the rate
            return report_of(at_rate(FPS_25, scan_type=ScanType.INTERLACED), FPS_23_976)[3]

        assert i18n.install("fr") == "fr"
        french = line()
        assert french == FROM_25
        assert i18n.install(name) == name
        translated = line()
        assert translated != french and "{" not in translated and "i/s" not in translated
        assert "25" in translated and "23.976" in translated and "24" in translated
        assert not translated.startswith("Cadence")  # the name of the row too


def interlaced_media(**video: object) -> MediaInfo:
    """The compliant movie of :func:`media`, as a 25 i/s interlaced source (``video``: changes of
    its video stream).
    """
    info = media(audio=[media().audio[0]])
    assert info.video is not None
    info.video.frame_rate, info.video.scan_type = FPS_25, ScanType.INTERLACED
    for name, value in video.items():
        setattr(info.video, name, value)
    return info


def report_of(info: MediaInfo, rate: FrameRate | None = None, **fields: object) -> list[str]:
    title = new_title(FILM, Analysis(FILM, info=info))
    for name, value in fields.items():
        setattr(title, name, value)
    return describe_title(title, rate)


def fields_line(lines: list[str]) -> str | None:
    """The line of a report about the fields of the video, if it has one."""
    found = [line for line in lines if line.startswith("Désentrelacement")]
    assert len(found) <= 1
    return found[0] if found else None


DEINTERLACED = "Désentrelacement : désentrelacée à l'encodage (bwdif)"
LEFT_INTERLACED = (
    "Désentrelacement : aucun, la source entrelacée est encodée telle quelle "
    "(effet de peigne possible)"
)
FORCED = (
    "Désentrelacement : forcé, bien que la source ne soit pas annoncée entrelacée "
    "(légère perte de netteté verticale)"
)
COPIED_INTERLACED = (
    "Désentrelacement : aucun : les trames de la source entrelacée sont copiées telles quelles "
    "(expérimental)"
)


class TestTheFieldsOfTheVideo:
    """The report says what the encoding does about an interlaced video, as the plan decides it."""

    @pytest.mark.parametrize(
        ("mode", "interlaced", "line"),
        [
            (Deinterlace.AUTO, True, DEINTERLACED),
            (Deinterlace.ON, True, DEINTERLACED),
            (Deinterlace.OFF, True, LEFT_INTERLACED),
            (Deinterlace.ON, False, FORCED),
            (Deinterlace.AUTO, False, None),
            (Deinterlace.OFF, False, None),
        ],
    )
    def test_the_choice_and_the_analysis_decide_what_is_said(
        self, mode: Deinterlace, interlaced: bool, line: str | None
    ) -> None:
        info = interlaced_media() if interlaced else media(audio=[media().audio[0]])
        assert fields_line(report_of(info, FPS_25, deinterlace=mode)) == line

    def test_the_line_comes_right_after_the_video(self) -> None:
        lines = report_of(interlaced_media(), FPS_25)
        video = next(i for i, line in enumerate(lines) if line.startswith("Vidéo :"))
        assert lines[video + 1] == DEINTERLACED
        assert "25i — conforme" in lines[video]

    @pytest.mark.parametrize("mode", list(EncodingMode))
    @pytest.mark.parametrize("compliant", [True, False], ids=["compliant", "to convert"])
    def test_it_is_said_whatever_the_verdict_and_the_way_the_video_is_encoded(
        self, mode: EncodingMode, compliant: bool
    ) -> None:
        info = interlaced_media() if compliant else interlaced_media(codec="hevc")
        lines = report_of(info, FPS_25, encoding=mode)
        # a compliant video that is copied keeps its fields; any other is deinterlaced
        copied = compliant and mode is EncodingMode.REMUX
        assert fields_line(lines) == (COPIED_INTERLACED if copied else DEINTERLACED)
        assert ("à convertir" in lines[2]) is (not compliant)

    def test_a_1080i_video_is_copied_with_its_format_and_its_fields_said(self) -> None:
        lines = report_of(interlaced_media(), FPS_25, encoding=EncodingMode.REMUX)
        assert lines[2].endswith(
            "25i — conforme — copiée sans ré-encodage (1920×1080 entrelacé à 25 i/s) "
            "si son examen le permet (expérimental)"
        )
        assert fields_line(lines) == COPIED_INTERLACED
        assert not any("copie impossible" in line or "bwdif" in line for line in lines)

    def test_a_copy_that_the_rate_refuses_is_deinterlaced_with_the_refusal_said(self) -> None:
        lines = report_of(interlaced_media(), FPS_23_976, encoding=EncodingMode.REMUX)
        assert "ré-encodée, copie impossible : cadence de 25 i/s" in "\n".join(lines)
        assert fields_line(lines) == DEINTERLACED

    def test_asking_for_deinterlacing_refuses_the_copy_of_a_1080i_video(self) -> None:
        lines = report_of(
            interlaced_media(),
            FPS_25,
            encoding=EncodingMode.REMUX,
            deinterlace=Deinterlace.ON,
        )
        assert "ré-encodée, copie impossible : désentrelacement demandé" in "\n".join(lines)
        assert fields_line(lines) == DEINTERLACED

    def test_a_1080i_video_with_deinterlacing_off_is_copied_too(self) -> None:
        lines = report_of(
            interlaced_media(),
            FPS_25,
            encoding=EncodingMode.REMUX,
            deinterlace=Deinterlace.OFF,
        )
        assert fields_line(lines) == COPIED_INTERLACED

    def test_a_progressive_video_is_still_reported_as_before(self) -> None:
        for mode in EncodingMode:
            lines = report_of(media(audio=[media().audio[0]]), FPS_23_976, encoding=mode)
            assert fields_line(lines) is None
            assert not any("entrel" in line for line in lines)

    @pytest.mark.parametrize("mode", list(Deinterlace))
    def test_a_title_that_is_not_analysed_or_without_a_video_has_no_line(
        self, mode: Deinterlace
    ) -> None:
        unanalysed = new_title(FILM)
        unanalysed.deinterlace = mode
        assert fields_line(describe_title(unanalysed)) is None
        assert fields_line(report_of(media(video=None), None, deinterlace=mode)) is None

    @pytest.mark.parametrize("rate", [None, FPS_23_976])
    def test_asking_for_deinterlacing_makes_the_copy_impossible_as_the_plan_does(
        self, rate: FrameRate | None
    ) -> None:
        title = new_title(FILM, Analysis(FILM, info=media(audio=[media().audio[0]])))
        title.encoding = EncodingMode.REMUX
        title.deinterlace = Deinterlace.ON
        lines = describe_title(title, rate)
        assert "ré-encodée, copie impossible : désentrelacement demandé" in "\n".join(lines)
        assert "copiée sans" not in "\n".join(lines)
        assert fields_line(lines) == FORCED

    def test_the_copy_of_a_progressive_video_is_still_possible_without_that_choice(self) -> None:
        for mode in (Deinterlace.AUTO, Deinterlace.OFF):
            lines = report_of(
                media(audio=[media().audio[0]]),
                FPS_23_976,
                encoding=EncodingMode.REMUX,
                deinterlace=mode,
            )
            assert "copiée sans ré-encodage (1920×1080 progressif à 23.976 i/s) " in "\n".join(
                lines
            )

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", ["en", "de", "es", "it"])
    def test_the_lines_are_translated(self, name: str) -> None:
        def three_lines() -> list[str]:
            reports = [
                report_of(interlaced_media(), FPS_25),
                report_of(interlaced_media(), FPS_25, deinterlace=Deinterlace.OFF),
                # the rate of the source is the disc's: no line about the rate between
                report_of(media(audio=[media().audio[0]]), FPS_23_976, deinterlace=Deinterlace.ON),
            ]
            return [lines[3] for lines in reports]  # file, container, video, then the fields

        assert i18n.install("fr") == "fr"
        french = three_lines()
        assert french == [DEINTERLACED, LEFT_INTERLACED, FORCED]
        assert i18n.install(name) == name
        for line, original in zip(three_lines(), french, strict=True):
            assert line != original and "{" not in line
            assert line.split(":")[0] != original.split(":")[0]  # the name of the row too


NATIVE_TFF = (
    "Désentrelacement : 1080i natif, les trames sont gardées "
    "(la trame du haut en premier ; expérimental)"
)
NATIVE_BFF = NATIVE_TFF.replace("du haut", "du bas")


def native_media(**video: object) -> MediaInfo:
    """A 1920x1080 25 i/s interlaced 4:2:0 source whose fields come top first (what the plan can
    keep as fields on a disc at 25 or 29.97 i/s)."""
    return interlaced_media(**{"field_order": FieldOrder.TFF, **video})


class TestTheFieldsKeptAsTheyAre:
    """The report of a title that asks for its fields (EXPERIMENTAL): kept when the plan keeps
    them, else what the plan does instead and why not.
    """

    def test_a_source_that_can_be_kept_is_said_to_be_kept(self) -> None:
        lines = report_of(native_media(), FPS_25, deinterlace=Deinterlace.FIELDS)
        assert fields_line(lines) == NATIVE_TFF

    def test_the_order_of_the_fields_is_the_one_of_the_analysis(self) -> None:
        info = native_media(field_order=FieldOrder.BFF)
        assert fields_line(report_of(info, FPS_25, deinterlace=Deinterlace.FIELDS)) == NATIVE_BFF

    def test_the_other_disc_rate_of_1080i_keeps_them_too(self) -> None:
        info = native_media(frame_rate=FPS_29_97)
        lines = report_of(info, FPS_29_97, deinterlace=Deinterlace.FIELDS)
        assert fields_line(lines) == NATIVE_TFF

    @pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.ON, Deinterlace.OFF])
    def test_only_the_choice_of_the_fields_keeps_them(self, mode: Deinterlace) -> None:
        assert "natif" not in (fields_line(report_of(native_media(), FPS_25, deinterlace=mode)))

    def test_the_fields_are_kept_whatever_the_verdict_and_the_way_the_video_is_encoded(
        self,
    ) -> None:
        for mode in EncodingMode:
            for info, compliant in ((native_media(), True), (native_media(codec="hevc"), False)):
                lines = report_of(info, FPS_25, encoding=mode, deinterlace=Deinterlace.FIELDS)
                # a copy keeps the fields as they are, said as a copy; an encoding says its own
                copied = compliant and mode is EncodingMode.REMUX
                assert fields_line(lines) == (COPIED_INTERLACED if copied else NATIVE_TFF)
                assert ("copiée sans" in "\n".join(lines)) is copied

    def test_a_copy_asked_with_the_fields_of_an_interlaced_video_is_possible_as_the_plan_does(
        self,
    ) -> None:
        lines = report_of(
            native_media(), FPS_25, encoding=EncodingMode.REMUX, deinterlace=Deinterlace.FIELDS
        )
        text = "\n".join(lines)
        assert "copiée sans ré-encodage (1920×1080 entrelacé à 25 i/s)" in text
        assert "copie impossible" not in text and "1080i natif" not in text

    def test_a_copy_asked_with_the_fields_of_a_progressive_video_says_it_is_impossible(
        self,
    ) -> None:
        # nothing interlaced to keep: only an encoding can build the fields of this video
        lines = report_of(
            media(audio=[media().audio[0]]),
            FPS_23_976,
            encoding=EncodingMode.REMUX,
            deinterlace=Deinterlace.FIELDS,
        )
        text = "\n".join(lines)
        assert "ré-encodée, copie impossible : 1080i natif demandé" in text
        assert "copiée sans" not in text

    @pytest.mark.parametrize(
        ("rate", "video", "reason"),
        [
            (FPS_23_976, {}, "disque à 23.976 i/s, il faut 25 ou 29.97 i/s"),
            (FPS_29_97, {}, "source à 25 i/s, le disque est à 29.97 i/s"),
            (FPS_25, {"width": 1440}, "image de 1440×1080, il faut 1920×1080"),
            (FPS_25, {"pixel_format": "yuv422p"}, "couleurs en yuv422p, il faut du 4:2:0"),
            (FPS_25, {"field_order": None}, "ordre des trames inconnu (analysez de nouveau"),
        ],
    )
    def test_what_prevents_them_is_said_after_what_is_done_instead(
        self, rate: FrameRate, video: dict[str, object], reason: str
    ) -> None:
        lines = report_of(native_media(**video), rate, deinterlace=Deinterlace.FIELDS)
        # treated as in the automatic mode: the source is announced interlaced, so deinterlaced
        assert fields_line(lines) is not None
        assert fields_line(lines).startswith(f"{DEINTERLACED} ; 1080i natif impossible (")  # type: ignore[union-attr]
        assert reason in fields_line(lines)  # type: ignore[operator]

    def test_a_progressive_source_is_left_as_it_is_and_the_reason_is_the_only_thing_said(
        self,
    ) -> None:
        info = media(audio=[media().audio[0]])
        line = fields_line(report_of(info, FPS_23_976, deinterlace=Deinterlace.FIELDS))
        assert line is not None and line.startswith("Désentrelacement : 1080i natif impossible (")
        # the disc has no fields at all: that is the reason, and nothing is deinterlaced
        assert "disque à 23.976 i/s, il faut 25 ou 29.97 i/s" in line and "bwdif" not in line
        line = fields_line(report_of(at_rate(FPS_25), FPS_25, deinterlace=Deinterlace.FIELDS))
        assert line is not None and "demande une source progressive à 50 i/s ou entrelacée" in line
        assert "bwdif" not in line

    def test_a_disc_that_is_left_out_leaves_out_the_conditions_that_only_it_decides(self) -> None:
        lines = report_of(native_media(), None, deinterlace=Deinterlace.FIELDS)
        assert fields_line(lines) == NATIVE_TFF

    def test_a_title_that_is_not_analysed_says_nothing(self) -> None:
        title = new_title(FILM)
        title.deinterlace = Deinterlace.FIELDS
        assert fields_line(describe_title(title, FPS_25)) is None

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", ["en", "de", "es", "it"])
    def test_the_lines_are_translated(self, name: str) -> None:
        def lines() -> list[str]:
            kept = report_of(native_media(), FPS_25, deinterlace=Deinterlace.FIELDS)
            refused = report_of(native_media(), FPS_23_976, deinterlace=Deinterlace.FIELDS)
            # file, container, video, then the fields (after the rate, for a disc at 23.976)
            return [kept[3], refused[4]]

        assert i18n.install("fr") == "fr"
        french = lines()
        assert french[0] == NATIVE_TFF and "1080i natif impossible" in french[1]
        assert i18n.install(name) == name
        for line, original in zip(lines(), french, strict=True):
            assert line != original and "{" not in line
            assert line.split(":")[0] != original.split(":")[0]  # the name of the row too
            assert "1080i" in line  # the figure survives the translation


class TestMenuMusic:
    """A sound file chosen as the music of a menu: taken with its length, refused without sound."""

    def test_a_sound_file_is_taken_with_its_length(self) -> None:
        path = Path("theme.mp3")
        info = MediaInfo(path=path, duration_ms=185_300, audio=[AudioStreamInfo(index=0)])
        assert menu_music(path, lambda _: info) == MenuMusic(path=path, duration_ms=185_300)

    def test_a_video_with_sound_is_taken_for_its_sound(self) -> None:
        path = Path("clip.mp4")
        assert menu_music(path, lambda _: media(path=path)).duration_ms == media().duration_ms

    def test_a_file_without_sound_is_refused(self) -> None:
        path = Path("muet.mp4")
        with pytest.raises(ProbeError, match=r"« muet\.mp4 » ne contient aucune piste audio"):
            menu_music(path, lambda _: media(path=path, audio=[]))

    def test_a_file_that_cannot_be_read_is_refused(self) -> None:
        def probe(path: Path) -> MediaInfo:
            raise ProbeError("ffprobe n'a pas pu lire « notes.txt »")

        with pytest.raises(ProbeError, match=r"notes\.txt"):
            menu_music(Path("notes.txt"), probe)

    def test_a_length_that_the_file_does_not_tell_stays_unknown(self) -> None:
        path = Path("flux.aac")
        info = MediaInfo(path=path, duration_ms=0, audio=[AudioStreamInfo(index=0)])
        assert menu_music(path, lambda _: info) == MenuMusic(path=path)

    def test_without_ffprobe_the_file_is_taken_as_it_is(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def probe(path: Path) -> MediaInfo:
            raise BackendUnavailableError("« ffprobe » est introuvable")

        monkeypatch.setattr(media_import, "probe_sound", probe)  # the one used by default
        assert menu_music(Path("theme.mp3")) == MenuMusic(path=Path("theme.mp3"))

    def test_the_fades_stay_when_the_file_is_replaced(self) -> None:
        """They are those of the menu, not of the file: the length is that of the new one."""
        new = MenuMusic(path=Path("new.mp3"), duration_ms=20_000)
        assert keeping_fades(new, None) == new
        previous = MenuMusic(path=Path("old.mp3"), duration_ms=10_000, fade_out_ms=3_000)
        assert keeping_fades(new, previous) == MenuMusic(
            path=Path("new.mp3"), duration_ms=20_000, fade_out_ms=3_000
        )


#: A manifest of DASH: ffmpeg, given such a file, opens the sound that it names.
_MANIFEST = (
    '<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" '
    'profiles="urn:mpeg:dash:profile:isoff-on-demand:2011" mediaPresentationDuration="PT1S">'
    '<Period><AdaptationSet mimeType="audio/mp4"><Representation id="1" bandwidth="128000">'
    "<BaseURL>private.m4a</BaseURL></Representation></AdaptationSet></Period></MPD>"
)


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="ffprobe required")
@pytest.mark.parametrize(
    "start",  # what makes the file look like a sound that a template accepts
    [b"<!--ftypjp2 -->\n", b"ID3\x03\x00\x10\x00\x00\x00\x00<!--123456fLaC -->\n"],
)
def test_a_manifest_named_like_a_sound_does_not_make_ffmpeg_read_another_file(
    start: bytes, tmp_path: Path
) -> None:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", "private.m4a"],
        cwd=tmp_path,
        check=True,
    )
    music = tmp_path / "music1.m4a"
    music.write_bytes(start + _MANIFEST.encode())
    with pytest.raises(ProbeError, match=r"« music1\.m4a » n'est pas un son"):
        menu_music(music)


class TestMenuVideo:
    """A video chosen to play behind a menu (since 2.8.0): measured when it is chosen."""

    def test_its_length_is_kept_in_milliseconds(self) -> None:
        path = Path("loop.mp4")
        assert menu_video(path, lambda _: MenuVideo(0, 12.3456)) == 12_346
        assert menu_video(path, lambda _: MenuVideo(0, 0.0001)) == 1

    def test_without_ffprobe_the_file_is_taken_as_it_is(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def probe(path: Path) -> MenuVideo:
            raise BackendUnavailableError("« ffprobe » est introuvable")

        monkeypatch.setattr(media_import, "probe_menu_video", probe)  # the one used by default
        assert menu_video(Path("loop.mp4")) is None

    def test_a_file_without_a_video_is_refused(self) -> None:
        def probe(path: Path) -> MenuVideo:
            raise ProbeError("« notes.txt » ne contient aucune image vidéo.")

        with pytest.raises(ProbeError, match=r"notes\.txt"):
            menu_video(Path("notes.txt"), probe)

    def test_the_videos_found_again_are_measured_again(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        lengths = {Path("a.mp4"): 5.0, Path("b.mp4"): 7.0}
        probed: list[Path] = []

        def probe(path: Path) -> MenuVideo:
            probed.append(path)
            if path not in lengths:
                raise ProbeError("illisible")
            return MenuVideo(0, lengths[path])

        monkeypatch.setattr(media_import, "probe_menu_video", probe)

        def menu(name: str, path: str | None, length: int | None) -> Menu:
            video = None if path is None else Path(path)
            background = Background(
                kind=BackgroundKind.VIDEO, video_path=video, video_duration_ms=length
            )
            return Menu(name=name, background=background)

        project = Project(
            menus=[
                menu("a", "a.mp4", 9_000),
                menu("a again", "a.mp4", None),
                menu("b", "b.mp4", 7_000),
                menu("gone", "c.mp4", 1_000),
                menu("colour", None, None),
            ]
        )
        found = remeasured_videos(project, {Path("a.mp4"), Path("b.mp4"), Path("c.mp4")})
        lengths_found = [m.background.video_duration_ms for m in found.menus]
        assert lengths_found == [5_000, 5_000, 7_000, None, None]
        assert probed == [Path("a.mp4"), Path("b.mp4"), Path("c.mp4")]  # each file once
        assert project.menus[0].background.video_duration_ms == 9_000  # not modified
        assert found.menus[2] is project.menus[2] and found.menus[4] is project.menus[4]
        assert remeasured_videos(project, {Path("other.mp4")}) is project
