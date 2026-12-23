"""What the tests of the chapter menus of the qualification disc share: the project of the plain
disc with its two pages (or without, a disc made without the option), its plan, and the changes that
a test makes to a plan to see the judge fail.

A plan is a tree of frozen dataclasses: a test that wants a wrong disc builds it with
``dataclasses.replace`` from the plan of the right one, and never from the generator's own rules.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from bdstyler.bdmv.plan import ButtonPlan, Destination, DiscPlan, MenuPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core import qualification_chapter_menus as pages
from bdstyler.models import FPS_23_976, Project

from .qualification_support import make_sources, media

__all__ = [
    "LANGUAGES",
    "MAIN",
    "PAGE_1",
    "PAGE_2",
    "button_of",
    "plan_of",
    "project_of",
    "retargeted",
    "sources_in",
    "unlinked",
    "with_default",
    "with_end",
    "with_music",
]

#: Where the menus stand in the plan of the disc: the main menu, the two pages, the languages.
MAIN, PAGE_1, PAGE_2, LANGUAGES = 0, 1, 2, 3


def sources_in(folder: Path) -> q.QualificationSources:
    """The sources of the tool (its subtitle files written), without the source of a cadence."""
    return replace(make_sources(folder), cadence=None)


def project_of(
    sources: q.QualificationSources, *, spec: q.QualificationSpec = q.FULL, configured: bool = True
) -> Project:
    """The project of the plain disc, with its two generated pages unless ``configured`` is false
    (a disc made without the option)."""
    project = q.build_project(sources, spec=spec, **media(sources, FPS_23_976))
    if configured:
        pages.configure(project)
    return project


def plan_of(
    sources: q.QualificationSources, *, spec: q.QualificationSpec = q.FULL, configured: bool = True
) -> DiscPlan:
    """The plan that the compilation makes of :func:`project_of`."""
    return compile_project(project_of(sources, spec=spec, configured=configured))


def button_of(menu: MenuPlan, label: str) -> ButtonPlan:
    """The button of ``menu`` that has the label ``label``."""
    (found,) = (button for button in menu.buttons if button.label == label)
    return found


def _changed(plan: DiscPlan, place: int, menu: MenuPlan) -> DiscPlan:
    menus = list(plan.menus)
    menus[place] = menu
    return replace(plan, menus=tuple(menus))


def retargeted(plan: DiscPlan, place: int, label: str, jump: Destination | None) -> DiscPlan:
    """``plan`` where the button ``label`` of the menu at ``place`` leads to ``jump``."""
    menu = plan.menus[place]
    buttons = tuple(
        replace(button, jump=jump) if button.label == label else button for button in menu.buttons
    )
    return _changed(plan, place, replace(menu, buttons=buttons))


def unlinked(plan: DiscPlan, place: int, label: str, *, remove: bool = False) -> DiscPlan:
    """``plan`` where no arrow of the menu at ``place`` leads to the button ``label`` any more
    (it is still there, and nothing reaches it); with ``remove`` the button is gone too, and the
    rest of the page is as it was."""
    menu = plan.menus[place]
    gone = button_of(menu, label).id
    buttons = tuple(
        replace(
            button,
            neighbors=replace(
                button.neighbors,
                **{
                    key: None
                    for key in ("up", "down", "left", "right")
                    if getattr(button.neighbors, key) == gone
                },
            ),
        )
        for button in menu.buttons
        if not remove or button.id != gone
    )
    default = menu.default_button if menu.default_button != gone else buttons[0].id
    return _changed(plan, place, replace(menu, buttons=buttons, default_button=default))


def with_music(plan: DiscPlan, place: int) -> DiscPlan:
    """``plan`` where the menu at ``place`` plays a music."""
    return _changed(plan, place, replace(plan.menus[place], music=Path("musique.flac")))


def with_default(plan: DiscPlan, place: int, label: str) -> DiscPlan:
    """``plan`` where the menu at ``place`` opens on the button ``label``."""
    menu = plan.menus[place]
    return _changed(plan, place, replace(menu, default_button=button_of(menu, label).id))


def with_end(plan: DiscPlan, title: int, jump: Destination) -> DiscPlan:
    """``plan`` where the title at ``title`` (from 0) leads to ``jump`` at its end."""
    titles = list(plan.titles)
    titles[title] = replace(titles[title], end=jump)
    return replace(plan, titles=tuple(titles))
