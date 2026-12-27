"""Building blocks: geometry, colors, frame rates, menus, navigation."""

from __future__ import annotations

import pytest

from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    RGBA,
    AudioStreamInfo,
    Button,
    ButtonStyle,
    Direction,
    DiscType,
    FontStyle,
    FrameRate,
    ImageElement,
    Menu,
    MenuResolution,
    Navigation,
    Project,
    Rect,
    ShapeElement,
    StateStyle,
    TextElement,
    Title,
    normalize_color,
    with_alpha,
)


class TestRect:
    def test_rejects_empty_size(self) -> None:
        with pytest.raises(ValueError):
            Rect(0, 0, 0, 10)
        with pytest.raises(ValueError):
            Rect(0, 0, 10, -1)

    def test_edges_and_center(self) -> None:
        rect = Rect(10, 20, 100, 50)
        assert (rect.right, rect.bottom) == (110, 70)
        assert rect.center == (60.0, 45.0)

    def test_contains_and_intersects(self) -> None:
        frame = Rect(0, 0, 1920, 1080)
        assert frame.contains(Rect(0, 0, 1920, 1080))
        assert not frame.contains(Rect(1900, 0, 100, 10))
        assert Rect(0, 0, 10, 10).intersects(Rect(5, 5, 10, 10))
        assert not Rect(0, 0, 10, 10).intersects(Rect(10, 0, 10, 10))  # adjoining edges

    def test_clamped_into_moves_without_resizing(self) -> None:
        frame = Rect(0, 0, 1920, 1080)
        assert Rect(1900, -30, 100, 50).clamped_into(frame) == Rect(1820, 0, 100, 50)

    def test_clamped_into_larger_than_bounds_aligns_top_left(self) -> None:
        assert Rect(50, 50, 300, 300).clamped_into(Rect(0, 0, 100, 100)) == Rect(0, 0, 300, 300)


class TestColor:
    def test_parse_with_and_without_alpha(self) -> None:
        assert RGBA.from_hex("#112233") == RGBA(0x11, 0x22, 0x33, 255)
        assert RGBA.from_hex("#11223344") == RGBA(0x11, 0x22, 0x33, 0x44)

    @pytest.mark.parametrize("bad", ["", "112233", "#12345", "#GGGGGG", "#1122334455"])
    def test_rejects_invalid(self, bad: str) -> None:
        with pytest.raises(ValueError):
            RGBA.from_hex(bad)

    def test_normalize_is_canonical_uppercase_with_alpha(self) -> None:
        assert normalize_color("#abcdef") == "#ABCDEFFF"

    def test_with_alpha_clamps(self) -> None:
        assert with_alpha("#112233FF", 300) == "#112233FF"
        assert with_alpha("#112233FF", -5) == "#11223300"


class TestFrameRate:
    def test_parse_fraction_and_decimals_snap_to_standard(self) -> None:
        assert FrameRate.parse("24000/1001") == FPS_23_976
        assert FrameRate.parse("23.976") == FPS_23_976
        assert FrameRate.parse("24") == FPS_24
        assert FrameRate.parse("25/1") == FPS_25
        assert FrameRate.parse("29.97") == FPS_29_97
        assert FrameRate.parse("50") == FPS_50
        assert FrameRate.parse("59.94") == FPS_59_94

    def test_non_standard_rate_is_kept(self) -> None:
        assert FrameRate.parse("30").label == "30.000"

    def test_canonical_form(self) -> None:
        assert FrameRate(48000, 2002) == FPS_23_976

    def test_labels(self) -> None:
        assert [r.label for r in (FPS_23_976, FPS_24, FPS_29_97, FPS_59_94)] == [
            "23.976",
            "24",
            "29.97",
            "59.94",
        ]

    @pytest.mark.parametrize(
        "bad",
        ["", "abc", "0", "-5", "10/0", "nan", "inf", "1e400", "1e-400", "1e-320", "0.0009", "2e6"],
    )
    def test_rejects_invalid(self, bad: str) -> None:
        with pytest.raises(ValueError, match=r"Cadence invalide"):
            FrameRate.parse(bad)

    @pytest.mark.parametrize(
        ("numerator", "denominator"),
        [
            pytest.param(1, 10**400, id="1 / 10^400"),
            pytest.param(10**400, 1, id="10^400"),
            pytest.param(1, 10**320, id="1 / 10^320"),
            pytest.param(1, 1001, id="1 / 1001"),
            pytest.param(1_000_001, 1, id="1000001"),
            pytest.param(10**30, 1, id="10^30"),
        ],
    )
    def test_a_rate_that_no_float_divides_by_is_refused(
        self, numerator: int, denominator: int
    ) -> None:
        with pytest.raises(ValueError, match=r"entre 0\.001 et 1000000"):
            FrameRate(numerator, denominator)

    @pytest.mark.parametrize(
        ("numerator", "denominator"), [(1, 1000), (1, 1), (90000, 1), (1_000_000, 1)]
    )
    def test_the_limits_are_rates(self, numerator: int, denominator: int) -> None:
        assert FrameRate(numerator, denominator).value > 0


class TestResolution:
    def test_sizes(self) -> None:
        assert MenuResolution.HD_1080.size == (1920, 1080)
        assert MenuResolution.HD_720.size == (1280, 720)

    def test_each_resolution_belongs_to_one_video_format(self) -> None:
        """A disc has one video format and its menus have its size: no size is refused by itself
        any more (see ``tests/models/test_video_format.py``).
        """
        assert {resolution.video_format.menu_resolution for resolution in MenuResolution} == set(
            MenuResolution
        )


class TestDiscType:
    def test_names(self) -> None:
        assert [disc.label for disc in DiscType] == ["BD-25", "BD-50", "DVD-5", "DVD-9"]
        assert [disc.avchd for disc in DiscType] == [False, False, True, True]


class TestNavigation:
    def test_get_set_targets_and_clear(self) -> None:
        nav = Navigation(up="a", down="b")
        nav.set(Direction.LEFT, "a")
        assert nav.get(Direction.UP) == "a"
        assert nav.targets() == ["a", "b", "a"]
        assert nav.clear_target("a") is True
        assert nav.targets() == ["b"]
        assert nav.clear_target("zzz") is False


class TestMenu:
    def test_default_button_falls_back_to_first(self) -> None:
        first, second = Button(label="1"), Button(label="2")
        menu = Menu(elements=[ShapeElement(), first, second])
        assert menu.default_button() is first
        menu.default_button_id = second.id
        assert menu.default_button() is second
        menu.default_button_id = "inconnu"
        assert menu.default_button() is first  # broken reference → falls back on the first one

    def test_get_button_ignores_non_buttons(self) -> None:
        shape = ShapeElement()
        menu = Menu(elements=[shape])
        assert menu.get_element(shape.id) is shape
        assert menu.get_button(shape.id) is None
        assert menu.get_button(None) is None

    def test_reachable_buttons_follow_navigation(self) -> None:
        a, b, c = Button(label="a"), Button(label="b"), Button(label="c")
        a.navigation = Navigation(down=b.id)
        b.navigation = Navigation(up=a.id)
        menu = Menu(elements=[a, b, c])
        assert menu.reachable_buttons() == {a.id, b.id}  # c is isolated
        assert Menu().reachable_buttons() == set()

    def test_index_of(self) -> None:
        button = Button()
        menu = Menu(elements=[ShapeElement(), button])
        assert menu.index_of(button.id) == 1
        with pytest.raises(ValueError):
            menu.index_of("absent")


class TestProject:
    def test_new_has_main_menu(self) -> None:
        project = Project.new("X")
        assert len(project.menus) == 1
        assert project.top_menu_id == project.menus[0].id
        assert project.main_menu() is project.menus[0]

    def test_main_menu_falls_back_to_first_menu(self) -> None:
        project = Project.new()
        project.top_menu_id = "disparu"
        assert project.main_menu() is project.menus[0]

    def test_add_remove(self) -> None:
        project = Project()
        menu = Menu(name="A")
        project.add_menu(menu)
        assert project.top_menu_id == menu.id  # the first menu added becomes the main one
        assert project.remove_menu(menu.id) is menu
        with pytest.raises(KeyError):
            project.remove_menu(menu.id)

    def test_a_popup_menu_is_found_with_its_title(self) -> None:
        project = Project.new()
        main = project.menus[0]
        titles = [Title(name=name) for name in ("Un", "Deux", "Trois")]
        for title in titles:
            project.add_title(title)
        first, last = Menu(), Menu()
        titles[0].popup, titles[2].popup = first, last
        assert [project.find_menu(menu.id) for menu in (main, first, last)] == [main, first, last]
        assert project.popup_owner(first.id) is titles[0]
        assert project.popup_owner(last.id) is titles[2]
        assert project.popup_owner(main.id) is None
        assert project.every_menu() == [main, first, last]
        project.remove_title(titles[0].id)
        assert project.find_menu(first.id) is None and project.every_menu() == [main, last]

    @pytest.mark.parametrize("nothing", [None, "", "disparu"])
    def test_no_menu_has_no_identifier(self, nothing: str | None) -> None:
        project = Project.new()
        project.add_title(Title(popup=Menu()))
        project.add_title(Title())
        assert project.find_menu(nothing) is None and project.popup_owner(nothing) is None

    def test_a_popup_menu_is_never_the_main_menu(self) -> None:
        """Not even when it is the only one, or the one that the file names: what starts the disc
        and what the "Menu" key opens would show nothing."""
        project = Project()
        popup = Menu()
        project.add_title(Title(popup=popup))
        assert project.main_menu() is None
        project.top_menu_id = popup.id
        assert project.main_menu() is None
        main = Menu()
        project.menus.append(main)
        assert project.main_menu() is main


class TestLimits:
    """Numbers no menu needs are refused rather than handed to Qt, which counts in 32 bits: a
    font of billions of pixels, read from a damaged project file, made the editor crash.
    """

    def test_a_rectangle_stays_within_a_million_pixels(self) -> None:
        Rect(-1_000_000, 1_000_000, 1_000_000, 1)  # the bounds themselves are allowed
        for x, y, width, height in (
            (1_000_001, 0, 10, 10),
            (0, -1_000_001, 10, 10),
            (0, 0, 1_000_001, 10),
            (0, 0, 10, 2**40),
        ):
            with pytest.raises(ValueError, match="hors limites"):
                Rect(x, y, width, height)

    def test_the_message_names_the_field_its_value_and_its_bounds(self) -> None:
        with pytest.raises(ValueError) as refused:
            FontStyle(size=2**63)
        assert str(refused.value) == f"FontStyle.size : valeur {2**63} hors limites (de 1 à 2000)"

    def test_font_sizes_outlines_and_radii_are_bounded(self) -> None:
        FontStyle(size=2000)
        ShapeElement(stroke_width=1000, corner_radius=1_000_000)
        StateStyle(border_width=1000)
        ButtonStyle(corner_radius=1_000_000)
        for make in (
            lambda: FontStyle(size=0),
            lambda: FontStyle(size=2001),
            lambda: ShapeElement(stroke_width=-1),
            lambda: ShapeElement(stroke_width=1001),
            lambda: ShapeElement(corner_radius=1_000_001),
            lambda: StateStyle(border_width=-1),
            lambda: StateStyle(border_width=1001),
            lambda: ButtonStyle(corner_radius=-1),
            lambda: ButtonStyle(corner_radius=1_000_001),
        ):
            with pytest.raises(ValueError):
                make()

    def test_the_effects_of_an_element_are_bounded(self) -> None:
        TextElement(outline_width=100, shadow_dx=-500, shadow_dy=500, shadow_blur=100)
        TextElement(outline_width=0, shadow_blur=0)
        ImageElement(opacity=0)
        ShapeElement(rotation=359, gradient_angle=359, shadow_dx=500, shadow_dy=-500)
        for make in (
            lambda: TextElement(outline_width=-1),
            lambda: TextElement(outline_width=101),
            lambda: TextElement(shadow_dx=501),
            lambda: TextElement(shadow_dy=-501),
            lambda: TextElement(shadow_blur=-1),
            lambda: TextElement(shadow_blur=101),
            lambda: ImageElement(opacity=-1),
            lambda: ImageElement(opacity=101),
            lambda: ShapeElement(rotation=-1),
            lambda: ShapeElement(rotation=360),
            lambda: ShapeElement(gradient_angle=-1),
            lambda: ShapeElement(gradient_angle=360),
            lambda: ShapeElement(shadow_dx=-501),
            lambda: ShapeElement(shadow_dy=501),
            lambda: ShapeElement(shadow_blur=2**40),
        ):
            with pytest.raises(ValueError, match="hors limites"):
                make()

    def test_an_audio_stream_has_channels_and_a_sample_rate(self) -> None:
        # Zero channels in a project file stopped the compilation with an error of the plan.
        AudioStreamInfo(channels=1, sample_rate=8000)
        with pytest.raises(ValueError, match="canaux et fréquence"):
            AudioStreamInfo(channels=0)
        with pytest.raises(ValueError, match="canaux et fréquence"):
            AudioStreamInfo(sample_rate=-48000)
