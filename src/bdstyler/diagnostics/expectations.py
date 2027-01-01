"""What a disc compiled from a plan should do, in the terms of :mod:`.semantics`.

Derived from :class:`~bdstyler.bdmv.plan.DiscPlan` alone, with code of its own: not from the
writer (``bdmvkit_writer``), so that a mistake of the writer in reading the plan is not repeated
by the judge.
"""

from __future__ import annotations

from bdstyler.bdmv.plan import (
    ButtonPlan,
    Destination,
    DestinationKind,
    DiscPlan,
    MenuPlan,
    disc_language,
)
from bdstyler.diagnostics.audio_types import expected_sounds
from bdstyler.diagnostics.semantics import (
    ExpectedButton,
    ExpectedDisc,
    ExpectedMenu,
    ExpectedTitle,
)
from bdstyler.diagnostics.video_format import expected_video


def expectations_from_plan(plan: DiscPlan) -> ExpectedDisc:
    """The disc that ``plan`` describes: its movies, then its menus, in the order of the disc."""
    menus = sorted(plan.menus, key=lambda menu: menu.number)
    if [menu.number for menu in menus] != list(range(1, len(menus) + 1)):
        raise ValueError("the menus of the plan are not numbered from 1 without a gap")
    slugs = {menu.number: menu.slug for menu in menus}

    def destination(target: Destination | None) -> str | None:
        if target is None:
            return None
        match target.kind:
            case DestinationKind.TITLE:
                return f"title:{target.number}"
            case DestinationKind.CHAPTER:
                return f"chapter:{target.number}:{target.chapter}"
            case DestinationKind.MENU:
                return f"menu:{slugs[target.number]}"
            case DestinationKind.RESUME:
                return "resume"
            case _:
                return "stop"

    def button(plan_button: ButtonPlan) -> ExpectedButton:
        rect, near = plan_button.rect, plan_button.neighbors
        neighbors = {"up": near.up, "down": near.down, "left": near.left, "right": near.right}
        return ExpectedButton(
            id=plan_button.id,
            label=plan_button.label,
            x=rect.x,
            y=rect.y,
            width=rect.width,
            height=rect.height,
            jump=destination(plan_button.jump),
            audio=plan_button.audio,
            subtitle=plan_button.subtitle,
            neighbors={key: target for key, target in neighbors.items() if target is not None},
            sequence=plan.sequences[plan_button.sequence - 1] if plan_button.sequence else (),
            audio_language=plan_button.audio_language,
            subtitle_language=plan_button.subtitle_language,
        )

    def menu(plan_menu: MenuPlan) -> ExpectedMenu:
        return ExpectedMenu(
            id=plan_menu.slug,
            name=plan_menu.name,
            default=plan_menu.default_button,
            buttons=tuple(button(item) for item in plan_menu.buttons),
            width=plan_menu.width,
            height=plan_menu.height,
            music=plan_menu.music is not None,
            video=plan_menu.video is not None,
            end=destination(plan_menu.end),
            hold=plan_menu.hold_s,
        )

    return ExpectedDisc(
        titles=tuple(
            ExpectedTitle(
                name=title.name,
                chapters=len(title.chapters),
                audio=len(title.audio),
                subtitles=len(title.subtitles),
                default_subtitle=title.default_subtitle,
                end=destination(title.end),
                sounds=expected_sounds(title.audio),
                popup=None if title.popup is None else menu(title.popup),
                sound_languages=tuple(disc_language(track.language) for track in title.audio),
                text_languages=tuple(disc_language(track.language) for track in title.subtitles),
            )
            for title in sorted(plan.titles, key=lambda title: title.number)
        ),
        menus=tuple(menu(item) for item in menus),
        first_play=destination(plan.first_play),
        # a plan without a menu names none: the key then plays the first movie, as the guide
        # promises ("How a disc is built")
        top_menu="title:1" if plan.top_menu is None else destination(plan.top_menu),
        video=expected_video(
            plan.frame_size, (plan.frame_rate.numerator, plan.frame_rate.denominator)
        ),
    )
