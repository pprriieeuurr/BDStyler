"""The size gauge on its own: text, bar, tooltip, menu and lock, from hand-made usages.

No window here (the windows that hold it are in ``test_size_gauge_windows.py``): the gauge is
shown a :class:`~bdstyler.core.pipeline.DiscUsage` and asked what it makes of it. Never click the
gauge: its menu opens at once and waits for a choice, which a test cannot make; the choices are
the ``QAction`` of ``choice_actions``, triggered.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import replace

import pytest
from PySide6 import QtGui
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPalette, QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QMenu, QToolButton, QWidget

from bdstyler import i18n
from bdstyler.bdmv import DiscPlan
from bdstyler.bdmv.plan import compile_project
from bdstyler.core import disc_choices
from bdstyler.core.disc_choices import DISC_TYPE, SUBTITLE_SIZE, VIDEO_QUALITY
from bdstyler.core.pipeline import BD25_BYTES, DiscUsage, UsageLevel, usage_lines
from bdstyler.gui import size_gauge
from bdstyler.gui.design.widgets import menu_headings
from bdstyler.gui.qt_utils import TONES, tone
from bdstyler.gui.size_gauge import GaugeLook, SizeGauge
from bdstyler.models import DiscType, Project, VideoQuality

GB = 1_000_000_000
BD25, BD50 = DiscType.BD25, DiscType.BD50
STANDARD, FIT = VideoQuality.STANDARD, VideoQuality.FIT
#: The fitted rates of the two titles of the sample project.
SOME_RATES = (20_000_000, 20_000_000)

#: What is not written in English (the patterns of ``tests/gui/test_languages.py``).
_FRENCH = re.compile(
    r"[àâçéèêëîïôûùüÿœæ«»]| [:;?!%](?=\s|$)"
    r"|\b(?:aucune?|introuvable|fichiers?|dossiers?|boutons?|titres?|pistes?|chapitres?"
    r"|avec|dans|une|des|les|sur|projet|disque|langue)\b",
    re.IGNORECASE,
)
_FRENCH_ONLY = re.compile(r"[çâêîôûëïÿœæ]| [:;?!](?=\s|$)", re.IGNORECASE)


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
@pytest.fixture
def plan(qapp: QApplication, sample_project: Project) -> DiscPlan:
    """A plan to give the usages: it is the plan that makes a usage more than "incomplete"."""
    return compile_project(sample_project)


@pytest.fixture
def usage(plan: DiscPlan) -> Callable[..., DiscUsage]:
    """Makes the usage of a disc whose size is at most ``bound`` bytes (``None``: not known)."""

    def make(
        bound: int | None,
        disc: DiscType = BD25,
        quality: VideoQuality = STANDARD,
        rates: tuple[int, ...] | None = None,
    ) -> DiscUsage:
        return DiscUsage(
            disc,
            quality,
            size_bound=bound,
            video_rates=rates,
            plan=replace(plan, disc_type=disc, video_quality=quality),
        )

    return make


@pytest.fixture
def levels(usage: Callable[..., DiscUsage]) -> dict[UsageLevel, DiscUsage]:
    """One usage for each level of the gauge, in the order of the levels."""
    return {
        UsageLevel.UNKNOWN: usage(None),
        UsageLevel.INCOMPLETE: DiscUsage(BD25, STANDARD, problem="Aucun titre."),
        UsageLevel.FITS: usage(10 * GB, quality=FIT, rates=SOME_RATES),
        UsageLevel.TIGHT: usage(23 * GB, quality=FIT, rates=SOME_RATES),
        UsageLevel.MAY_EXCEED: usage(30 * GB),
        UsageLevel.EXCEEDS: usage(60 * GB),
    }


@pytest.fixture
def gauge(qapp: QApplication) -> Iterator[SizeGauge]:
    each = SizeGauge()
    yield each
    each.deleteLater()


@pytest.fixture
def requests(gauge: SizeGauge) -> list[tuple[str, object]]:
    """What the gauge asks for, in order."""
    asked: list[tuple[str, object]] = []
    gauge.choiceRequested.connect(lambda field, value: asked.append((field, value)))
    return asked


def checked(gauge: SizeGauge) -> dict[tuple[str, str], bool]:
    return {key: action.isChecked() for key, action in gauge.choice_actions.items()}


def menu_texts(gauge: SizeGauge) -> list[str]:
    """Every text that the menu shows, with its tooltip."""
    menu = gauge.menu()
    assert isinstance(menu, QMenu)
    return [text for action in menu.actions() for text in (action.text(), action.toolTip())]


def picture(widget: QWidget) -> QImage:
    widget.resize(widget.sizeHint())
    return widget.grab().toImage()


def dark_palette() -> QPalette:
    palette = QPalette(QApplication.palette())
    palette.setColor(QPalette.ColorRole.Window, QColor("#202124"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#e8eaed"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#e8eaed"))
    return palette


@pytest.fixture
def scheme(qapp: QApplication) -> Iterator[Callable[[bool], None]]:
    """``scheme(True)``: the application shows the dark color scheme, ``scheme(False)`` a light
    one; what it had comes back. It starts light: a window of BDStyler of an earlier test leaves
    the application dark, with its own style sheet.
    """
    saved, sheet = QApplication.palette(), qapp.styleSheet()
    qapp.setStyleSheet("")
    light = qapp.style().standardPalette()

    def use(dark: bool) -> None:
        QApplication.setPalette(dark_palette() if dark else light)

    use(False)
    yield use
    QApplication.setPalette(saved)
    qapp.setStyleSheet(sheet)


# --------------------------------------------------------------------------- #
class TestText:
    @pytest.mark.parametrize(
        ("bound", "disc", "french", "english"),
        [
            (18_400_000_000, BD25, "≤ 18,4 Go / BD-25", "≤ 18.4 GB / BD-25"),
            (700_000_000, BD25, "≤ 700 Mo / BD-25", "≤ 700 MB / BD-25"),
            (48_560_000_000, BD50, "≤ 48,6 Go / BD-50", "≤ 48.6 GB / BD-50"),
            (60 * GB, BD25, "≤ 60,0 Go / BD-25", "≤ 60.0 GB / BD-25"),
        ],
    )
    def test_a_size_is_told_as_an_upper_bound(
        self,
        gauge: SizeGauge,
        usage: Callable[..., DiscUsage],
        language: None,
        bound: int,
        disc: DiscType,
        french: str,
        english: str,
    ) -> None:
        gauge.set_usage(usage(bound, disc))
        assert gauge.text() == french
        i18n.install("en")
        gauge.set_usage(usage(bound, disc))
        assert gauge.text() == english

    def test_no_size_is_told_as_unknown_whatever_the_reason(
        self, gauge: SizeGauge, levels: dict[UsageLevel, DiscUsage], language: None
    ) -> None:
        for level in (UsageLevel.UNKNOWN, UsageLevel.INCOMPLETE):
            gauge.set_usage(levels[level])
            assert gauge.text() == "Taille inconnue"
        gauge.set_usage(None)
        assert gauge.text() == "Taille inconnue"
        i18n.install("en")
        gauge.set_usage(levels[UsageLevel.UNKNOWN])
        assert gauge.text() == "Size unknown"

    def test_it_is_a_button_that_says_what_it_is(self, gauge: SizeGauge) -> None:
        assert gauge.objectName() == "sizeGauge"
        assert gauge.accessibleName() == "Taille du disque"
        assert gauge.focusPolicy() == Qt.FocusPolicy.TabFocus
        assert gauge.popupMode() == QToolButton.ToolButtonPopupMode.InstantPopup
        assert gauge.menu() is not None

    def test_the_accessible_description_is_the_size(
        self, gauge: SizeGauge, usage: Callable[..., DiscUsage]
    ) -> None:
        gauge.set_usage(usage(18_400_000_000))
        assert gauge.accessibleDescription() == "≤ 18,4 Go / BD-25"

    def test_it_starts_with_no_size(self, gauge: SizeGauge) -> None:
        assert gauge.text() == "Taille inconnue"
        assert gauge.look() == GaugeLook(0.0, None, False)
        assert not any(checked(gauge).values())


class TestLook:
    @pytest.mark.parametrize(
        ("level", "fraction", "tone_name", "hatched"),
        [
            (UsageLevel.UNKNOWN, 0.0, None, False),
            (UsageLevel.INCOMPLETE, 0.0, None, False),
            (UsageLevel.FITS, 10 * GB / BD25_BYTES, "success", False),
            (UsageLevel.TIGHT, 23 * GB / BD25_BYTES, "warning", False),
            (UsageLevel.MAY_EXCEED, 1.0, "warning", True),
            (UsageLevel.EXCEEDS, 1.0, "error", True),
        ],
    )
    def test_each_level_has_its_look(
        self,
        gauge: SizeGauge,
        levels: dict[UsageLevel, DiscUsage],
        level: UsageLevel,
        fraction: float,
        tone_name: str | None,
        hatched: bool,
    ) -> None:
        gauge.set_usage(levels[level])
        assert gauge.look().tone == tone_name
        assert gauge.look().hatched is hatched
        assert gauge.look().fraction == pytest.approx(fraction)

    def test_a_disc_far_over_its_room_fills_the_bar_and_no_more(
        self, gauge: SizeGauge, usage: Callable[..., DiscUsage]
    ) -> None:
        over = usage(round(2.37 * BD25_BYTES))
        assert over.fraction is not None and over.fraction > 2
        gauge.set_usage(over)
        assert gauge.look() == GaugeLook(1.0, "error", True)

    def test_a_size_that_is_not_known_fills_nothing(
        self, gauge: SizeGauge, levels: dict[UsageLevel, DiscUsage]
    ) -> None:
        gauge.set_usage(levels[UsageLevel.FITS])
        gauge.set_usage(None)
        assert gauge.look() == GaugeLook(0.0, None, False)

    @pytest.mark.parametrize("quality", [STANDARD, VideoQuality.HIGH])
    def test_a_constant_quality_is_hatched_a_fitted_video_is_not(
        self, gauge: SizeGauge, usage: Callable[..., DiscUsage], quality: VideoQuality
    ) -> None:
        gauge.set_usage(usage(10 * GB, quality=quality))
        assert gauge.look().hatched is True
        gauge.set_usage(usage(10 * GB, quality=FIT, rates=SOME_RATES))
        assert gauge.look().hatched is False

    def test_the_look_follows_the_usage_and_nothing_else(
        self, gauge: SizeGauge, levels: dict[UsageLevel, DiscUsage]
    ) -> None:
        for usage_ in levels.values():
            gauge.set_usage(usage_)
            assert gauge.look() == gauge.look()
            assert gauge.look().tone in {None, "success", "warning", "error"}


class TestTooltip:
    HINT = "Cliquez pour choisir le disque et la qualité de la vidéo."

    def test_it_says_the_usage_then_how_to_choose(
        self, gauge: SizeGauge, levels: dict[UsageLevel, DiscUsage]
    ) -> None:
        for level, each in levels.items():
            gauge.set_usage(each)
            assert gauge.tip_lines() == [*usage_lines(each), self.HINT], level

    @staticmethod
    def shown(gauge: SizeGauge) -> list[str]:
        """The lines that Qt shows for the tooltip of ``gauge``, as it reads it."""
        document = QTextDocument()
        document.setHtml(gauge.toolTip())
        return re.split("[\n\u2028]", document.toPlainText())

    def test_the_lines_stay_lines_for_qt(
        self, gauge: SizeGauge, levels: dict[UsageLevel, DiscUsage]
    ) -> None:
        for level, each in levels.items():
            gauge.set_usage(each)
            assert self.shown(gauge) == gauge.tip_lines(), level
        gauge.set_locked("Pas pendant\nla compilation.")  # a line break in a line is one too
        assert self.shown(gauge)[-2:] == ["Pas pendant", "la compilation."]

    @pytest.mark.parametrize(
        "name",
        [
            "Fête <b>1</b> & <i>2</i>",
            "<h1>Titre</h1>",
            "a &lt;b&gt; & &amp; c",
            "<br>x<br>y",
        ],
    )
    def test_a_name_that_looks_like_markup_is_text(
        self, gauge: SizeGauge, levels: dict[UsageLevel, DiscUsage], name: str
    ) -> None:
        """The sentences hold the name of a title or of a menu, which Qt would read as rich text:
        the tags would be eaten and the lines would run together.
        """
        problem = f"« {name} » n'a pas encore de vidéo."
        each = replace(levels[UsageLevel.INCOMPLETE], problem=problem)
        assert QtGui.Qt.mightBeRichText(usage_lines(each)[0])  # what it was before
        gauge.set_usage(each)
        assert QtGui.Qt.mightBeRichText(gauge.toolTip())  # said to be rich text: Qt need not guess
        lines = self.shown(gauge)
        assert lines == gauge.tip_lines()
        assert len(lines) == 2 and problem in lines[0] and lines[1] == self.HINT

    def test_an_incomplete_project_says_why(
        self, gauge: SizeGauge, levels: dict[UsageLevel, DiscUsage]
    ) -> None:
        gauge.set_usage(levels[UsageLevel.INCOMPLETE])
        assert "Aucun titre." in "\n".join(gauge.tip_lines())

    def test_with_no_usage_it_only_says_how_to_choose(self, gauge: SizeGauge) -> None:
        gauge.set_usage(None)
        assert gauge.tip_lines() == [self.HINT]

    def test_a_nearly_full_disc_says_it_was_never_burned(
        self, gauge: SizeGauge, levels: dict[UsageLevel, DiscUsage]
    ) -> None:
        gauge.set_usage(levels[UsageLevel.TIGHT])
        assert "n'a encore été gravé" in "\n".join(gauge.tip_lines())
        gauge.set_usage(levels[UsageLevel.FITS])
        assert "n'a encore été gravé" not in "\n".join(gauge.tip_lines())

    def test_a_locked_gauge_says_why_instead_of_how_to_choose(
        self, gauge: SizeGauge, levels: dict[UsageLevel, DiscUsage]
    ) -> None:
        each = levels[UsageLevel.MAY_EXCEED]
        gauge.set_usage(each)
        gauge.set_locked("Pas pendant la compilation.")
        assert gauge.tip_lines() == [*usage_lines(each), "Pas pendant la compilation."]
        assert self.HINT not in gauge.tip_lines()
        gauge.set_usage(levels[UsageLevel.FITS])  # a new usage keeps the lock
        assert gauge.tip_lines()[-1] == "Pas pendant la compilation."
        gauge.set_locked("")
        assert gauge.tip_lines() == [*usage_lines(levels[UsageLevel.FITS]), self.HINT]


class TestMenu:
    def test_it_offers_the_disc_then_the_quality_in_the_order_of_the_table(
        self, gauge: SizeGauge
    ) -> None:
        menu = gauge.menu()
        assert isinstance(menu, QMenu)
        assert menu_headings(menu) == ["Type de disque", "Qualité de la vidéo"]
        entries = [action.text() for action in menu.actions() if not action.property("menuHeading")]
        assert entries == [
            option.name for each in (DISC_TYPE, VIDEO_QUALITY) for option in each.options
        ]
        assert list(gauge.choice_actions) == [
            (each.field, option.key)
            for each in (DISC_TYPE, VIDEO_QUALITY)
            for option in each.options
        ]

    def test_the_headings_are_shown_in_the_style_of_the_interface(
        self, qapp: QApplication, gauge: SizeGauge
    ) -> None:
        """A section drawn by a style sheet that styles the separators is a line, and the text of
        the heading is lost: the two groups of the menu were then run together.
        """
        menu = gauge.menu()
        assert isinstance(menu, QMenu)
        headings = [a for a in menu.actions() if a.property("menuHeading")]
        assert len(headings) == 2
        menu.ensurePolished()
        menu.resize(menu.sizeHint())
        for action in headings:
            geometry = menu.actionGeometry(action)
            labels = [
                w
                for w in menu.findChildren(QLabel)
                if w.text() == action.text().upper() and geometry.intersects(w.geometry())
            ]
            assert len(labels) == 1 and labels[0].isEnabled()
            assert labels[0].property("role") == "caption" and not labels[0].isHidden()
            assert labels[0].sizeHint().width() <= geometry.width()  # whole, not cut

    def test_the_arrow_keys_go_past_the_headings(
        self, qapp: QApplication, gauge: SizeGauge
    ) -> None:
        menu = gauge.menu()
        assert isinstance(menu, QMenu)
        menu.popup(gauge.mapToGlobal(gauge.rect().bottomLeft()))
        try:
            reached = []
            for _ in range(len(gauge.choice_actions)):
                QTest.keyClick(menu, Qt.Key.Key_Down)
                reached.append(menu.activeAction())
            assert reached == list(gauge.choice_actions.values())
        finally:
            menu.hide()

    def test_each_entry_is_a_check_mark_and_says_what_it_does(self, gauge: SizeGauge) -> None:
        for (field, key), action in gauge.choice_actions.items():
            option = next(o for o in disc_choices.setting(field).options if o.key == key)
            assert action.isCheckable()
            assert action.text() == option.name
            if option.tooltip:
                assert action.toolTip() == option.tooltip
        menu = gauge.menu()
        assert isinstance(menu, QMenu) and menu.toolTipsVisible()
        assert gauge.choice_actions[("video_quality", "fit")].toolTip().startswith("Le débit moyen")

    def test_the_menu_offers_what_changes_the_size_and_nothing_else(self, gauge: SizeGauge) -> None:
        fields = {field for field, _ in gauge.choice_actions}
        assert fields == {each.field for each in disc_choices.DISC_SETTINGS if each.affects_size}
        assert fields == {"disc_type", "video_quality"}
        assert not any(field.startswith("subtitle") for field in fields)

    def test_a_setting_of_the_table_leaves_the_menu_when_it_does_not_change_the_size(
        self, monkeypatch: pytest.MonkeyPatch, qapp: QApplication
    ) -> None:
        table = (DISC_TYPE, replace(VIDEO_QUALITY, affects_size=False), SUBTITLE_SIZE)
        monkeypatch.setattr(size_gauge, "DISC_SETTINGS", table)
        each = SizeGauge()
        assert {field for field, _ in each.choice_actions} == {"disc_type"}
        menu = each.menu()
        assert isinstance(menu, QMenu)
        assert menu_headings(menu) == ["Type de disque"]
        each.deleteLater()

    def test_the_usage_carries_the_value_of_every_setting_the_menu_offers(
        self, usage: Callable[..., DiscUsage]
    ) -> None:
        # A later setting that changes the size gets its field in DiscUsage, or the gauge cannot
        # check it in its menu.
        known = usage(10 * GB)
        for each in disc_choices.DISC_SETTINGS:
            if each.affects_size:
                assert hasattr(known, each.field), each.field
                assert getattr(known, each.field) in [o.value for o in each.options]

    def test_exactly_one_entry_of_each_group_is_checked_as_the_usage_says(
        self, gauge: SizeGauge, usage: Callable[..., DiscUsage]
    ) -> None:
        gauge.set_usage(usage(10 * GB, BD25, STANDARD))
        assert [key for key, on in checked(gauge).items() if on] == [
            ("disc_type", "bd25"),
            ("video_quality", "standard"),
        ]
        gauge.set_usage(usage(10 * GB, BD50, FIT, SOME_RATES))
        assert [key for key, on in checked(gauge).items() if on] == [
            ("disc_type", "bd50"),
            ("video_quality", "fit"),
        ]
        gauge.set_usage(usage(10 * GB, BD25, VideoQuality.HIGH))
        assert [key for key, on in checked(gauge).items() if on] == [
            ("disc_type", "bd25"),
            ("video_quality", "high"),
        ]

    def test_a_project_that_cannot_be_compiled_still_shows_what_it_chose(
        self, gauge: SizeGauge
    ) -> None:
        gauge.set_usage(DiscUsage(BD50, FIT, problem="Aucun titre."))
        assert [key for key, on in checked(gauge).items() if on] == [
            ("disc_type", "bd50"),
            ("video_quality", "fit"),
        ]

    def test_no_usage_checks_nothing(
        self, gauge: SizeGauge, usage: Callable[..., DiscUsage]
    ) -> None:
        gauge.set_usage(usage(10 * GB, BD50, FIT, SOME_RATES))
        gauge.set_usage(None)
        assert not any(checked(gauge).values())

    def test_the_texts_of_the_menu_are_in_the_language_of_the_interface(
        self, language: None
    ) -> None:
        i18n.install("en")
        english = SizeGauge()
        menu = english.menu()
        assert isinstance(menu, QMenu)
        assert menu_headings(menu) == ["Disc type", "Video quality"]
        assert english.choice_actions[("disc_type", "bd50")].text() == "BD-50 (50 GB, two layers)"
        assert english.accessibleName() == "Disc size"
        english.deleteLater()


class TestChoosing:
    def test_a_choice_is_asked_once_with_the_value_not_its_text(
        self,
        gauge: SizeGauge,
        requests: list[tuple[str, object]],
        usage: Callable[..., DiscUsage],
    ) -> None:
        gauge.set_usage(usage(10 * GB, BD25, STANDARD))
        gauge.choice_actions[("disc_type", "bd50")].trigger()
        assert requests == [("disc_type", BD50)]
        assert requests[0][1] is BD50
        gauge.choice_actions[("video_quality", "fit")].trigger()
        assert requests[1:] == [("video_quality", FIT)]

    def test_showing_a_usage_asks_for_nothing(
        self,
        gauge: SizeGauge,
        requests: list[tuple[str, object]],
        usage: Callable[..., DiscUsage],
        levels: dict[UsageLevel, DiscUsage],
    ) -> None:
        for each in levels.values():
            gauge.set_usage(each)
        gauge.set_usage(usage(10 * GB, BD50, FIT, SOME_RATES))
        gauge.set_usage(None)
        gauge.set_locked("pourquoi")
        gauge.set_locked("")
        assert requests == []

    def test_the_choice_already_made_asks_for_nothing(
        self,
        gauge: SizeGauge,
        requests: list[tuple[str, object]],
        usage: Callable[..., DiscUsage],
    ) -> None:
        # Qt says "triggered" for the checked entry of an exclusive group too.
        gauge.set_usage(usage(10 * GB, BD25, STANDARD))
        gauge.choice_actions[("disc_type", "bd25")].trigger()
        gauge.choice_actions[("video_quality", "standard")].trigger()
        assert requests == []

    def test_the_menu_shows_what_the_usage_says_not_the_click(
        self,
        gauge: SizeGauge,
        requests: list[tuple[str, object]],
        usage: Callable[..., DiscUsage],
    ) -> None:
        gauge.set_usage(usage(10 * GB, BD25, STANDARD))
        gauge.choice_actions[("disc_type", "bd50")].trigger()  # nobody answers: refused
        assert checked(gauge)[("disc_type", "bd25")]
        assert not checked(gauge)[("disc_type", "bd50")]
        assert requests == [("disc_type", BD50)]

    def test_the_answer_to_a_choice_is_shown_at_once_and_the_same_choice_is_not_asked_again(
        self,
        gauge: SizeGauge,
        requests: list[tuple[str, object]],
        usage: Callable[..., DiscUsage],
    ) -> None:
        gauge.set_usage(usage(10 * GB, BD25, STANDARD))
        # The window takes the choice and shows the usage of the project that has changed.
        gauge.choiceRequested.connect(lambda *_: gauge.set_usage(usage(12 * GB, BD50, STANDARD)))
        gauge.choice_actions[("disc_type", "bd50")].trigger()
        assert gauge.text() == "≤ 12,0 Go / BD-50"
        assert checked(gauge)[("disc_type", "bd50")] and not checked(gauge)[("disc_type", "bd25")]
        gauge.choice_actions[("disc_type", "bd50")].trigger()
        assert requests == [("disc_type", BD50)]
        gauge.choice_actions[("disc_type", "bd25")].trigger()  # back: that is a choice
        assert requests[1:] == [("disc_type", BD25)]

    def test_with_no_usage_every_choice_is_asked(
        self, gauge: SizeGauge, requests: list[tuple[str, object]]
    ) -> None:
        gauge.choice_actions[("disc_type", "bd25")].trigger()
        assert requests == [("disc_type", BD25)]


class TestLock:
    def test_a_locked_gauge_is_disabled_and_a_released_one_is_not(self, gauge: SizeGauge) -> None:
        assert gauge.isEnabled()
        gauge.set_locked("Pas maintenant.")
        assert not gauge.isEnabled()
        gauge.set_locked("")
        assert gauge.isEnabled()

    def test_a_locked_menu_takes_no_choice(
        self,
        gauge: SizeGauge,
        requests: list[tuple[str, object]],
        usage: Callable[..., DiscUsage],
    ) -> None:
        gauge.set_usage(usage(10 * GB))
        gauge.set_locked("Pas maintenant.")
        assert not any(action.isEnabled() for action in gauge.choice_actions.values())
        for action in gauge.choice_actions.values():
            action.trigger()
        assert requests == []
        gauge.set_locked("")
        assert all(action.isEnabled() for action in gauge.choice_actions.values())
        gauge.choice_actions[("disc_type", "bd50")].trigger()
        assert requests == [("disc_type", BD50)]

    def test_a_click_on_a_locked_gauge_opens_nothing(self, gauge: SizeGauge) -> None:
        gauge.show()
        gauge.set_locked("Pas maintenant.")
        assert not gauge.isEnabled()  # a click on an enabled gauge would wait for a choice
        menu = gauge.menu()
        assert isinstance(menu, QMenu)
        opened: list[bool] = []
        menu.aboutToShow.connect(lambda: opened.append(True))
        QTest.mouseClick(gauge, Qt.MouseButton.LeftButton)
        assert opened == [] and not menu.isVisible()
        gauge.hide()


class TestGeometry:
    @staticmethod
    def hosted(gauge: SizeGauge) -> QWidget:
        """The gauge in a row, as in a status bar: all the room is its to take."""
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addStretch(1)
        layout.addWidget(gauge)
        row.resize(500, 30)
        row.show()
        return row

    @pytest.mark.parametrize("language_", ["fr", "de"])
    def test_the_width_of_the_compact_gauge_is_the_same_for_every_level(
        self, levels: dict[UsageLevel, DiscUsage], language: None, language_: str
    ) -> None:
        i18n.install(language_)
        gauge = SizeGauge()
        row = self.hosted(gauge)
        widths = set()
        for each in levels.values():
            gauge.set_usage(each)
            QApplication.processEvents()
            widths.add(gauge.width())
        gauge.set_usage(None)
        QApplication.processEvents()
        widths.add(gauge.width())
        assert widths == {gauge.sizeHint().width()}
        row.deleteLater()

    def test_the_compact_gauge_never_stretches_and_never_squeezes(self, gauge: SizeGauge) -> None:
        policy = gauge.sizePolicy()
        assert policy.horizontalPolicy().name == "Fixed"
        assert gauge.minimumSizeHint() == gauge.sizeHint()

    def test_the_longest_text_fits_in_the_compact_gauge(
        self, levels: dict[UsageLevel, DiscUsage], language: None
    ) -> None:
        for each_language in ("fr", "en", "de", "es", "it", "pl"):
            i18n.install(each_language)
            gauge = SizeGauge()
            row = self.hosted(gauge)
            for each in levels.values():
                gauge.set_usage(each)
                assert gauge.shown_text() == gauge.text(), (each_language, gauge.text())
            row.deleteLater()

    def test_the_bar_is_inside_the_gauge(
        self, gauge: SizeGauge, levels: dict[UsageLevel, DiscUsage]
    ) -> None:
        row = self.hosted(gauge)
        gauge.set_usage(levels[UsageLevel.FITS])
        bar = gauge.bar_rect()
        assert QRectF(gauge.rect()).contains(bar)
        assert bar.width() > 0 and bar.height() > 0
        row.deleteLater()

    def test_the_gauge_of_a_pane_takes_its_width_and_the_bar_takes_what_the_text_leaves(
        self, qapp: QApplication, levels: dict[UsageLevel, DiscUsage]
    ) -> None:
        wide = SizeGauge(expanding=True)
        wide.set_usage(levels[UsageLevel.FITS])
        assert wide.sizePolicy().horizontalPolicy().name == "Expanding"
        wide.resize(300, wide.sizeHint().height())
        narrow_bar = SizeGauge(expanding=True)
        narrow_bar.set_usage(levels[UsageLevel.FITS])
        narrow_bar.resize(wide.sizeHint().width(), wide.sizeHint().height())
        assert wide.bar_rect().width() > narrow_bar.bar_rect().width()
        assert wide.shown_text() == wide.text()
        wide.deleteLater()
        narrow_bar.deleteLater()

    def test_a_text_that_has_room_is_never_elided(
        self, qapp: QApplication, usage: Callable[..., DiscUsage]
    ) -> None:
        # The width of a text is measured exactly: rounded to the pixel, it elides a text that fits.
        gauge = SizeGauge(expanding=True)
        gauge.resize(400, gauge.sizeHint().height())
        for bound in (700_000_000, 4_370_000_000, 23_500_000_000, 30 * GB, 60 * GB, 999 * GB):
            for disc in (BD25, BD50):
                gauge.set_usage(usage(bound, disc))
                assert gauge.shown_text() == gauge.text(), gauge.text()
        gauge.deleteLater()

    @pytest.mark.parametrize("language_", ["fr", "de"])
    def test_a_long_text_never_widens_a_pane(
        self, levels: dict[UsageLevel, DiscUsage], language: None, language_: str
    ) -> None:
        i18n.install(language_)
        gauge = SizeGauge(expanding=True)
        smallest = gauge.minimumSizeHint().width()
        assert smallest < gauge.sizeHint().width()
        for each in levels.values():
            gauge.set_usage(each)
            assert gauge.minimumSizeHint().width() == smallest
        gauge.deleteLater()

    def test_a_squeezed_text_is_elided_and_stays_inside(
        self, levels: dict[UsageLevel, DiscUsage]
    ) -> None:
        gauge = SizeGauge(expanding=True)
        gauge.set_usage(levels[UsageLevel.MAY_EXCEED])
        gauge.resize(gauge.minimumSizeHint())
        shown = gauge.shown_text()
        assert shown != gauge.text() and shown.endswith("…")
        metrics = QFontMetricsF(gauge.font())
        assert metrics.horizontalAdvance(shown) <= gauge.width()
        assert QRectF(gauge.rect()).contains(gauge.bar_rect())
        assert gauge.bar_rect().width() > 0
        gauge.deleteLater()

    def test_the_height_does_not_depend_on_the_level(
        self, levels: dict[UsageLevel, DiscUsage], gauge: SizeGauge
    ) -> None:
        heights = set()
        for each in levels.values():
            gauge.set_usage(each)
            heights.add(gauge.sizeHint().height())
        assert len(heights) == 1


class TestPainting:
    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_every_level_paints_in_both_color_schemes(
        self,
        scheme: Callable[[bool], None],
        levels: dict[UsageLevel, DiscUsage],
        dark: bool,
    ) -> None:
        scheme(dark)
        gauge = SizeGauge()
        for each in (None, *levels.values()):
            gauge.set_usage(each)
            image = picture(gauge)
            assert not image.isNull() and image.width() == gauge.sizeHint().width()
        gauge.deleteLater()

    @staticmethod
    def fill(gauge: SizeGauge, image: QImage) -> list[str]:
        """The colors along the middle of the filled part of the bar, away from its ends."""
        bar, look = gauge.bar_rect(), gauge.look()
        y = round(bar.center().y())
        first = round(bar.left()) + 4
        last = round(bar.left() + bar.width() * look.fraction) - 4
        assert last > first
        return [image.pixelColor(x, y).name() for x in range(first, last)]

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_a_fitted_video_fills_the_bar_solid_in_the_color_of_its_level(
        self,
        scheme: Callable[[bool], None],
        levels: dict[UsageLevel, DiscUsage],
        dark: bool,
    ) -> None:
        scheme(dark)
        gauge = SizeGauge()
        for level, name in ((UsageLevel.FITS, "success"), (UsageLevel.TIGHT, "warning")):
            gauge.set_usage(levels[level])
            assert set(self.fill(gauge, picture(gauge))) == {tone(name)}, level
        gauge.deleteLater()

    @pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
    def test_an_upper_bound_is_hatched(
        self,
        scheme: Callable[[bool], None],
        usage: Callable[..., DiscUsage],
        dark: bool,
    ) -> None:
        scheme(dark)
        gauge = SizeGauge()
        gauge.set_usage(usage(23 * GB))  # the same room as the solid one, but not fitted
        colors = self.fill(gauge, picture(gauge))
        assert tone("warning") in colors  # the lines of the hatching
        assert len(set(colors)) > 1  # and what is between them
        gauge.deleteLater()

    def test_an_empty_bar_shows_no_tone(
        self, levels: dict[UsageLevel, DiscUsage], gauge: SizeGauge
    ) -> None:
        gauge.set_usage(levels[UsageLevel.UNKNOWN])
        image = picture(gauge)
        bar = gauge.bar_rect()
        y = round(bar.center().y())
        colors = {
            image.pixelColor(x, y).name()
            for x in range(round(bar.left()) + 4, round(bar.right()) - 4)
        }
        assert len(colors) == 1
        assert colors.isdisjoint({tone(name) for name in TONES})

    def test_the_color_follows_the_scheme_of_the_moment(
        self,
        scheme: Callable[[bool], None],
        levels: dict[UsageLevel, DiscUsage],
    ) -> None:
        # A change of the color scheme paints the same usage again, in the tones of the new one.
        gauge = SizeGauge()
        gauge.set_usage(levels[UsageLevel.FITS])
        scheme(False)
        assert set(self.fill(gauge, picture(gauge))) == {TONES["success"][0]}
        scheme(True)
        assert set(self.fill(gauge, picture(gauge))) == {TONES["success"][1]}
        scheme(False)
        assert set(self.fill(gauge, picture(gauge))) == {TONES["success"][0]}
        gauge.deleteLater()

    def test_the_pointer_and_a_press_are_painted(
        self, levels: dict[UsageLevel, DiscUsage], gauge: SizeGauge
    ) -> None:
        # Not by a style sheet: the gauge paints itself, so it paints these too.
        gauge.set_usage(levels[UsageLevel.FITS])
        corner = (2, gauge.sizeHint().height() // 2)

        def pixel() -> str:
            return picture(gauge).pixelColor(*corner).name(QColor.NameFormat.HexArgb)

        idle = pixel()
        gauge.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, True)
        hovered = pixel()
        gauge.setDown(True)
        pressed = pixel()
        gauge.setDown(False)
        gauge.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, False)
        assert len({idle, hovered, pressed}) == 3
        assert pixel() == idle

    def test_the_focus_is_painted(
        self, levels: dict[UsageLevel, DiscUsage], gauge: SizeGauge
    ) -> None:
        gauge.set_usage(levels[UsageLevel.FITS])
        gauge.show()
        gauge.setFocus(Qt.FocusReason.TabFocusReason)
        QApplication.processEvents()
        assert gauge.hasFocus()
        focused = picture(gauge)
        gauge.clearFocus()
        assert not gauge.hasFocus() and picture(gauge) != focused
        gauge.hide()

    def test_a_locked_gauge_is_painted_faded(
        self, levels: dict[UsageLevel, DiscUsage], gauge: SizeGauge
    ) -> None:
        gauge.set_usage(levels[UsageLevel.FITS])
        before = picture(gauge)
        gauge.set_locked("Pas maintenant.")
        assert picture(gauge) != before


class TestLanguages:
    @pytest.mark.parametrize("language_", ["en", "de", "es", "it", "pl"])
    def test_every_text_is_translated(
        self, levels: dict[UsageLevel, DiscUsage], language: None, language_: str
    ) -> None:
        i18n.install("fr")
        french = self.every_text(levels)
        i18n.install(language_)
        translated = self.every_text(levels)
        assert len(french) == len(translated)
        leftover = _FRENCH if language_ == "en" else _FRENCH_ONLY
        for source, shown in zip(french, translated, strict=True):
            assert not leftover.search(shown), (language_, shown)
            if re.search(r"[^\W\d_]{2,}", re.sub(r"\{[^{}]*\}", "", source)):
                assert shown != source, (language_, source)

    @staticmethod
    def every_text(levels: dict[UsageLevel, DiscUsage]) -> list[str]:
        """Label, tooltip, accessible texts and menu of a gauge in each level, in the language
        now installed (the texts are made when the gauge is). What the window gives it (the
        reason why a project cannot be compiled, the one of the lock) has no word here: it is
        the window's to translate.
        """
        gauge = SizeGauge()
        found = [gauge.accessibleName(), *menu_texts(gauge)]
        for each in levels.values():
            gauge.set_usage(replace(each, problem="#1") if each.problem else each)
            found += [gauge.text(), gauge.accessibleDescription(), *gauge.tip_lines()]
        gauge.set_locked("#2")
        found.append(gauge.tip_lines()[-1])
        gauge.deleteLater()
        return found

    def test_the_english_gauge_has_no_french_left(
        self, levels: dict[UsageLevel, DiscUsage], language: None
    ) -> None:
        i18n.install("en")
        assert [text for text in self.every_text(levels) if _FRENCH.search(text)] == []

    def test_a_size_follows_the_conventions_of_the_language(
        self, usage: Callable[..., DiscUsage], language: None
    ) -> None:
        for each_language, expected in {
            "fr": "≤ 4,4 Go / BD-25",
            "en": "≤ 4.4 GB / BD-25",
            "de": "≤ 4,4 GB / BD-25",
            "es": "≤ 4,4 GB / BD-25",
            "it": "≤ 4,4 GB / BD-25",
            "pl": "≤ 4,4 GB / BD-25",
        }.items():
            i18n.install(each_language)
            gauge = SizeGauge()
            gauge.set_usage(usage(4_370_000_000))
            assert gauge.text() == expected, each_language
            gauge.deleteLater()
