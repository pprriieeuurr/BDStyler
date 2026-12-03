"""Édition pure des chapitres et des pistes : nouvelles listes, refus explicites."""

from __future__ import annotations

import pytest

from bdstyler.core.chapters import (
    ChapterError,
    edit_chapter,
    insert_chapter,
    next_chapter_time,
    remove_chapters,
)
from bdstyler.core.tracks import TrackError, disc_numbers, moved, with_enabled, with_language
from bdstyler.models import Chapter, TrackSelection


def times(chapters: list[Chapter]) -> list[int]:
    return [chapter.time_ms for chapter in chapters]


@pytest.fixture
def chapters() -> list[Chapter]:
    return [Chapter(time_ms=600_000, name="Milieu"), Chapter(time_ms=0, name="Début")]


class TestChapters:
    def test_insert_returns_a_sorted_copy_and_the_position(self, chapters: list[Chapter]) -> None:
        result, position = insert_chapter(chapters, 300_000, "Quart")
        assert times(result) == [0, 300_000, 600_000] and position == 1
        assert times(chapters) == [600_000, 0]  # la liste reçue n'a pas bougé

    @pytest.mark.parametrize(
        ("time_ms", "duration", "fragment"),
        [
            (600_000, None, "commence déjà à 00:10:00.000"),
            (-1, None, "avant le début"),
            (3_600_000, 3_600_000, "au-delà de la fin de la vidéo (01:00:00.000)"),
        ],
    )
    def test_insert_refusals(
        self, chapters: list[Chapter], time_ms: int, duration: int | None, fragment: str
    ) -> None:
        with pytest.raises(ChapterError, match=fragment.replace("(", r"\(").replace(")", r"\)")):
            insert_chapter(chapters, time_ms, duration_ms=duration)

    def test_edit_time_resorts_and_reports_the_new_position(self, chapters: list[Chapter]) -> None:
        result, position = edit_chapter(chapters, 0, time_ms=900_000)  # « Début » déplacé
        assert [(c.time_ms, c.name) for c in result] == [(600_000, "Milieu"), (900_000, "Début")]
        assert position == 1

    def test_edit_name_is_stripped_and_same_time_is_not_a_duplicate(
        self, chapters: list[Chapter]
    ) -> None:
        result, position = edit_chapter(chapters, 1, time_ms=600_000, name="  Suite  ")
        assert result[1].name == "Suite" and position == 1

    def test_edit_refuses_a_duplicate_and_unknown_rows(self, chapters: list[Chapter]) -> None:
        with pytest.raises(ChapterError, match="commence déjà"):
            edit_chapter(chapters, 0, time_ms=600_000)
        with pytest.raises(IndexError):
            edit_chapter(chapters, 5, name="x")

    def test_remove_by_chronological_position(self, chapters: list[Chapter]) -> None:
        assert times(remove_chapters(chapters, [0])) == [600_000]
        assert remove_chapters(chapters, [0, 1]) == []
        assert times(remove_chapters(chapters, [])) == [0, 600_000]

    def test_next_time_follows_the_last_chapter(self, chapters: list[Chapter]) -> None:
        assert next_chapter_time([]) == 0
        assert next_chapter_time(chapters) == 660_000  # une minute après le dernier
        # trop près de la fin : à mi-chemin
        assert next_chapter_time(chapters, duration_ms=630_000) == 615_000


@pytest.fixture
def tracks() -> list[TrackSelection]:
    return [
        TrackSelection(stream_index=1, language="fre"),
        TrackSelection(stream_index=2, language="eng"),
        TrackSelection(stream_index=4, language="ger", enabled=False),
    ]


class TestTracks:
    def test_enable_and_disable(self, tracks: list[TrackSelection]) -> None:
        result = with_enabled(tracks, 4, True)
        assert [t.enabled for t in result] == [True, True, True]
        assert tracks[2].enabled is False  # copie
        assert [t.enabled for t in with_enabled(tracks, 1, False)] == [False, True, False]

    def test_the_last_checked_track_cannot_be_unchecked(self, tracks: list[TrackSelection]) -> None:
        only_one = with_enabled(tracks, 2, False)
        with pytest.raises(TrackError, match="Au moins une piste"):
            with_enabled(only_one, 1, False)
        assert with_enabled(only_one, 1, False, keep_one=False)[0].enabled is False

    def test_move_is_bounded(self, tracks: list[TrackSelection]) -> None:
        assert [t.stream_index for t in moved(tracks, 2, -1)] == [2, 1, 4]
        assert [t.stream_index for t in moved(tracks, 1, -5)] == [1, 2, 4]
        assert [t.stream_index for t in moved(tracks, 1, 10)] == [2, 4, 1]

    @pytest.mark.parametrize(("text", "expected"), [("ENG", "eng"), (" spa ", "spa")])
    def test_language_is_normalized(
        self, tracks: list[TrackSelection], text: str, expected: str
    ) -> None:
        assert with_language(tracks, 1, text)[0].language == expected

    @pytest.mark.parametrize("text", ["fr", "français", "e1g", ""])
    def test_language_must_be_three_letters(self, tracks: list[TrackSelection], text: str) -> None:
        with pytest.raises(TrackError, match="trois lettres"):
            with_language(tracks, 1, text)

    def test_unknown_stream_is_a_key_error(self, tracks: list[TrackSelection]) -> None:
        with pytest.raises(KeyError):
            moved(tracks, 9, 1)

    def test_disc_numbers_follow_the_order_of_checked_tracks(
        self, tracks: list[TrackSelection]
    ) -> None:
        assert disc_numbers(tracks) == {1: 1, 2: 2}
        assert disc_numbers(moved(with_enabled(tracks, 4, True), 4, -2)) == {4: 1, 1: 2, 2: 3}
